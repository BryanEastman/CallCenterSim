import simpy
import heapq
from enum import Enum
from datetime import datetime as dt
import datetime
from dataclasses import dataclass
from pathlib import Path
import os
import polars as pl

EXPORT_ROOT = Path(str(os.getenv("EXPORT_ROOT")))
CALL_LOG_PATH = EXPORT_ROOT / "call_logs"
STATE_LOG_PATH = EXPORT_ROOT / "agent_state_logs"


@dataclass
class AgentLog:
    agent_id: str
    agent_state: str
    agent_state_time: float

# call reasons to map eligible agent skills, with associated weights
class QueueSkills(Enum):
    COFFEE = ('coffee', 7)
    TEA = ('tea', 5)
    BURGER = ('burger', 2)
    HOTDOG = ('hotdog', 2)
    FOIEGRAS = ('foie gras', 1)

    def __init__(self, queuename, weight):
        self.queuename = queuename
        self.weight = weight

    # convenience function to dynamically weight queues with relative probs
    @property
    def queue_prob(self):
        return self.weight / sum([q.value[1] for q in QueueSkills])


class AgentState(Enum):
    AVAILABLE = "available"
    BREAK = "break"
    LUNCH = "lunch"
    OFFLINE = "offline"


class CallState(Enum):
    INACTIVE = "inactive"
    QUEUED = "active"
    CANCELED = "canceled"
    COMPLETED = "completed"
    TIMEOUT = "timeout"


class CallCenter:
    def __init__(
        self,
        env: simpy.Environment,
        agents_list: list[Agent],
        call_list: list[Call],
        day_start: int,
        day_end: int,
    ):
        self.env: simpy.Environment = env
        self.agents_list: list[Agent] = agents_list
        self.call_list: list[Call] = call_list
        self.day_start: int = day_start
        self.day_end: int = day_end
        self.day_string_formatted: str = dt.fromtimestamp(self.day_start).strftime(
            format="%y-%m-%d"
        )

        # manager lists for active and completed calls
        self.waiting_call_queue: list[Call] = []
        self.completed_calls: list[Call] = []

        # process initializers
        self.schedule_processes = [
            env.process(self.process_schedule(a)) for a in self.agents_list
        ]
        self.queue_processes = [
            env.process(self.queue_calls(call=c)) for c in self.call_list
        ]
        self.close_queues_proc = env.process(self.end_day())

        # log files
        self.call_log = []
        self.agent_state_log = []

    def handle_call(self, call: Call, agent: Agent):
        call.handled_at_time = self.env.now

        yield self.env.timeout(call.handle_time)

        call.completed_at_time = self.env.now
        call.handled_by = agent.agent_id
        agent.busy = False
        self.completed_calls.append(call)

    def queue_calls(self, call: Call):
        yield self.env.timeout(call.arrival_time - self.env.now)
        call.state = CallState.QUEUED
        heapq.heappush(self.waiting_call_queue, call)

        if isinstance(call, InboundCall):
            self.env.process(self.abandon_after_patience(call))

        self.dispatch_calls()

    def abandon_after_patience(self, call: InboundCall):
        yield self.env.timeout(call.patience)

        # after waiting, if not handled remove from queue and cancel
        if call.state == CallState.QUEUED:
            call.state = CallState.CANCELED
            call.canceled_at_time = self.env.now
            call.handle_time = 0

            self.completed_calls.append(call)
            self.waiting_call_queue.remove(call)

            heapq.heapify(self.waiting_call_queue)

    def process_schedule(self, agent: Agent):
        for state_name, time in agent.schedule:
            delay = time - self.env.now
            if delay > 0:
                yield self.env.timeout(delay)

            agent.state = state_name
            agent.state_start = self.env.now

            log_entry = AgentLog(agent.agent_id, agent._state.value, agent.env.now)
            self.agent_state_log.append(log_entry)

            self.dispatch_calls()

    def filter_agents(self, a: Agent):
        return a.state == AgentState.AVAILABLE and not a.busy

    def dispatch_calls(self):
        while self.waiting_call_queue:
            agents_available = sorted(
                filter(self.filter_agents, self.agents_list),
                key=lambda x: x.state_start,
            )
            next_agent: Agent | None = next(iter(agents_available), None)

            if next_agent is None:
                break

            next_agent.busy = True
            next_agent.state_start = self.env.now

            next_call: Call = heapq.heappop(self.waiting_call_queue)
            next_call.state = CallState.COMPLETED
            self.env.process(self.handle_call(next_call, next_agent))

    def end_day(self):
        yield self.env.timeout(self.day_end - self.env.now)

        for call in self.waiting_call_queue:
            if not isinstance(call, InboundCall):
                call.state = CallState.TIMEOUT
                call.canceled_at_time = self.env.now
                call.handle_time = 0
                self.completed_calls.append(call)

    def get_results(self):
        """Parse both logs and write csv to paths"""
        call_results = [
            (
                call.call_id,
                call.arrival_time,
                call.handled_at_time,
                call.handled_by, 
                call.canceled_at_time,
                call.completed_at_time,
                call.state.value,
                call.name,
            )
            for call in self.completed_calls
        ]

        agent_results = [
            (agent.agent_id, agent.agent_state, agent.agent_state_time)
            for agent in self.agent_state_log
        ]

        call_df = pl.DataFrame(
            call_results,
            schema=[
                "Call ID",
                "Arrival Time",
                "Handled Time",
                "Handled By",
                "Canceled Time",
                "Completed Time",
                "Call State",
                "Call Direction",
            ],
            orient="row",
            infer_schema_length=len(call_results),
        )

        agent_df = pl.DataFrame(
            agent_results,
            schema=["Agent ID", "Agent State", "Agent State Timestamp"],
            orient="row",
            infer_schema_length=len(call_results),
        )

        call_df.write_csv(CALL_LOG_PATH / f"{self.day_string_formatted}_calls.csv")
        agent_df.write_csv(STATE_LOG_PATH / f"{self.day_string_formatted}_statelog.csv")


class Agent(simpy.Resource):
    def __init__(
        self,
        agent_id: str,
        env: simpy.Environment,
        schedule: list[tuple[AgentState, int]],
        # skills: dict
    ):
        self.agent_id = agent_id
        self.env: simpy.Environment = env
        self._state: AgentState = AgentState.OFFLINE
        self.state_start: float = 0
        self.schedule: list[tuple[AgentState, int]] = schedule
        # self.skills = skills
        self.busy = False

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, value):
        self._state: AgentState = value

    def __lt__(self, other):
        return (self.state_start) < (other.state_start)


class Call:
    def __init__(
        self,
        env: simpy.Environment,
        call_id: str,
        arrival_time: int,
        handle_time: int,
        priority: int = -1,
    ):
        self.env = env
        self.call_id = call_id
        self.arrival_time = arrival_time
        self.handle_time = handle_time
        self._state: CallState = CallState.INACTIVE
        self.priority = priority
        self.name = None

        # event metadata
        self.handled_at_time: None | float = None
        self.handled_by: None | str = None
        self.canceled_at_time: None | float = None
        self.completed_at_time: None | float = None

    def __lt__(self, other):
        return (self.priority, self.arrival_time) < (other.priority, other.arrival_time)

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, value):
        self._state: CallState = value


class OutboundCall(Call):
    def __init__(
        self, env, call_id: str, arrival_time: int, handle_time: int, priority=1
    ):
        super().__init__(env, call_id, arrival_time, handle_time)
        self.priority = 1
        self.name = "Outbound"


class InboundCall(Call):
    def __init__(
        self, env, call_id: str, arrival_time: int, handle_time: int, patience: int
    ):
        super().__init__(env, call_id, arrival_time, handle_time)
        self.patience: int = patience
        self.priority = 0
        self.name = "Inbound"
