import random
import math
from .core import Position3D, FaultType, TaskType

BREAKDOWN_CHANCE = 0.01  # per move


class BaseRobotArm:
    SPEED = 8  # grid units per move; a full battery covers 160

    def __init__(self, arm_id: str, type_str: str):
        self.arm_id = arm_id
        self.type_str = type_str
        self.position = Position3D()
        self.is_operational = True
        self.fault_status = FaultType.NO_FAULT
        self.battery_level = 100
        self.fault_history = []
        self.status_text = "Idle"

    def move_to(self, new_pos: Position3D):
        raise NotImplementedError

    def consume_battery(self, amount: int):
        if not self.is_operational:
            return
        self.battery_level -= amount
        if self.battery_level <= 0:
            self.trigger_fault("Battery Depleted")

    def trigger_fault(self, cause: str):
        self.is_operational = False
        self.fault_status = random.choice([FaultType.MOTOR_FAILURE, FaultType.SENSOR_GLITCH])
        self.fault_history.append(f"{self.fault_status.value} due to {cause}")
        self.status_text = "FAULT"

    def charge(self, amount: int = 5):
        self.battery_level = min(100, self.battery_level + amount)

    def recover(self):
        if self.fault_status != FaultType.NO_FAULT:
            self.is_operational = True
            self.fault_status = FaultType.NO_FAULT
            self.battery_level = max(self.battery_level, 30)
            self.status_text = "Idle"

class MovementArm(BaseRobotArm):
    def __init__(self, arm_id: str):
        super().__init__(arm_id, "Movement")

    def move_to(self, new_pos: Position3D):
        if not self.is_operational:
            return

        if random.random() < BREAKDOWN_CHANCE:
            self.trigger_fault("Random during movement")
            return

        # Step towards the target without overshooting it.
        dx = new_pos.x - self.position.x
        dy = new_pos.y - self.position.y
        dist = math.hypot(dx, dy)
        if dist > 0:
            step = min(self.SPEED, dist)
            self.position.x += (dx/dist) * step
            self.position.y += (dy/dist) * step

        self.consume_battery(5)

class TaskArm(BaseRobotArm):
    SPEED = 10

    def __init__(self, arm_id: str):
        super().__init__(arm_id, "Task")

    def move_to(self, new_pos: Position3D):
        if not self.is_operational:
            return

        if random.random() < BREAKDOWN_CHANCE:
            self.trigger_fault("Random during movement")
            return

        # Step towards the target without overshooting it.
        dx = new_pos.x - self.position.x
        dy = new_pos.y - self.position.y
        dist = math.hypot(dx, dy)
        if dist > 0:
            step = min(self.SPEED, dist)
            self.position.x += (dx/dist) * step
            self.position.y += (dy/dist) * step

        self.consume_battery(5)

    def execute_task(self, task: TaskType, target: Position3D):
        if not self.is_operational:
            return

        self.move_to(target)
        if not self.is_operational:
            return

        self.consume_battery(10)
