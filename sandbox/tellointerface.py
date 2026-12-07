"""
Drone layer: one interface, one implementation per backend (sim / real).
The policy never imports this directly -- it talks to an Env (bottom of file).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import numpy as np


# ---------------------------------------------------------------------------
# Shared data: same fields, same units, sim and real
# ---------------------------------------------------------------------------
@dataclass
class TelloState:
    timestamp: float      # seconds
    height: float         # cm
    vx: float             # cm/s
    vy: float             # cm/s
    vz: float             # cm/s
    pitch: float          # degrees
    roll: float           # degrees
    yaw: float            # degrees
    battery: float        # %  (sim can return 100)

# ---------------------------------------------------------------------------
# Interface: only what EVERY backend must do
# ---------------------------------------------------------------------------
class TelloInterface(ABC):

    # --- lifecycle ---
    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    # --- flight ---
    @abstractmethod
    def takeoff(self) -> None: ...

    @abstractmethod
    def land(self) -> None: ...

    @abstractmethod
    def emergency_stop(self) -> None: ...

    # --- control: the ONLY command the policy's actions map to ---
    @abstractmethod
    def send_rc(self, lr: int, fb: int, ud: int, yaw: int) -> None:
        """Each value in [-100, 100]. Non-blocking."""

    # --- scripted helper (tests / setup, NOT part of the policy's actions) ---
    @abstractmethod
    def rotate(self, degrees: float) -> None:
        """Positive = clockwise, negative = counter-clockwise. Blocking."""

    # --- sensing ---
    @abstractmethod
    def get_state(self) -> TelloState: ...

    @abstractmethod
    def get_frame(self) -> np.ndarray:
        """RGB, uint8, shape (H, W, 3). Same H, W and FOV in sim and real."""

    @abstractmethod
    def stream_on(self) -> None: ...

    @abstractmethod
    def stream_off(self) -> None: ...


# ---------------------------------------------------------------------------
# Backend 1: Unreal (UnrealCV -> BP_Drone)
# ---------------------------------------------------------------------------
class SimTello(TelloInterface):

    def __init__(self, host: str = "127.0.0.1", port: int = 9000,
                 actor_name: str = "BP_Drone_C_0",
                 action_delay: float = 0.0,
                 frame_size: tuple = (720, 960)):
        self.host = host
        self.port = port
        self.actor_name = actor_name
        self.action_delay = action_delay   # match measured real-Tello latency
        self.frame_size = frame_size

    # interface methods: implement with UnrealCV commands
    def connect(self): raise NotImplementedError
    def close(self): raise NotImplementedError
    def takeoff(self): raise NotImplementedError
    def land(self): raise NotImplementedError
    def emergency_stop(self): raise NotImplementedError
    def send_rc(self, lr, fb, ud, yaw): raise NotImplementedError
    def rotate(self, degrees): raise NotImplementedError
    def get_state(self): raise NotImplementedError
    def get_frame(self): raise NotImplementedError
    def stream_on(self): pass        # always on in sim
    def stream_off(self): pass

    # --- sim-only (not in the interface) ---
    def teleport(self, x: float, y: float, z: float, yaw: float) -> None:
        raise NotImplementedError

    def pause(self) -> None:
        raise NotImplementedError

    def resume(self) -> None:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Backend 2: real drone (djitellopy over WiFi)
# ---------------------------------------------------------------------------
class RealTello(TelloInterface):

    def __init__(self, min_battery: float = 20.0,
                 max_height: float = 200.0,
                 keepalive_interval: float = 5.0):
        self.min_battery = min_battery
        self.max_height = max_height
        self.keepalive_interval = keepalive_interval
        self._drone = None               # djitellopy.Tello()

    # interface methods: implement with djitellopy
    def connect(self): raise NotImplementedError
    def close(self): raise NotImplementedError
    def takeoff(self): raise NotImplementedError
    def land(self): raise NotImplementedError
    def emergency_stop(self): raise NotImplementedError
    def send_rc(self, lr, fb, ud, yaw): raise NotImplementedError
    def rotate(self, degrees): raise NotImplementedError
    def get_state(self): raise NotImplementedError
    def get_frame(self): raise NotImplementedError
    def stream_on(self): raise NotImplementedError
    def stream_off(self): raise NotImplementedError

    # --- real-only (not in the interface) ---
    def check_battery(self) -> bool:
        raise NotImplementedError

    def is_within_limits(self, state: TelloState) -> bool:
        raise NotImplementedError

    def _keepalive(self) -> None:
        """Tello auto-lands if it gets no command for ~15 s."""
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Environment layer: what the policy actually talks to
# One per stage; each takes ANY TelloInterface.
# ---------------------------------------------------------------------------
class TelloEnv(ABC):

    def __init__(self, drone: TelloInterface, step_time: float = 0.1):
        self.drone = drone
        self.step_time = step_time       # fixed wait between action and observation

    @abstractmethod
    def reset(self):
        """Returns first observation."""

    @abstractmethod
    def step(self, action):
        """Returns (observation, reward, done, info)."""

    def close(self):
        self.drone.land()
        self.drone.close()

    # shared helpers: same in every stage so the policy transfers
    def _action_to_rc(self, action) -> tuple: raise NotImplementedError
    def _get_observation(self): raise NotImplementedError


class PretrainEnv(TelloEnv):      # uses SimTello -- data collection / demos
    def reset(self): raise NotImplementedError
    def step(self, action): raise NotImplementedError
    def record_demo(self): raise NotImplementedError


class TrainEnv(TelloEnv):         # uses SimTello -- RL training
    def reset(self): raise NotImplementedError
    def step(self, action): raise NotImplementedError
    def compute_reward(self, state: TelloState) -> float: raise NotImplementedError
    def is_done(self, state: TelloState) -> bool: raise NotImplementedError


class DeployEnv(TelloEnv):        # uses RealTello -- no reward, safety first
    def reset(self): raise NotImplementedError
    def step(self, action): raise NotImplementedError
    def safety_check(self, state: TelloState) -> bool: raise NotImplementedError