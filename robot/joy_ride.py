import sys
import argparse
import robot.components.servo as servo
from time import sleep
import gpiozero
import robot.processes.EdgeLineDetection as EdgeLineDetection
import robot.components.gyro as gyro
import robot.components.dribbler as dribbler
import robot.consts.data as data
import robot.consts.enum as enum
# from robot.components.vcnl import VCNL4040 as VCNL
import logging
import robot.components.openmvCamera as openmvCamera
from robot.processes.pidCalc import PidCalc
import robot.processes.gyroMovement as gyroMovement
import robot.processes.MultipleMotors as multipleMotors
import threading
from robot.hunterV2 import Hunter
from . import args

try:
    from machine import I2C
except ImportError:
    from smbus2 import SMBus as I2C  # For RPI compatibility

class Ride(Hunter):
    def __init__(self, args: argparse.Namespace):
        super().__init__(args)

        self.log = logging.LoggerAdapter(
            logging.getLogger(__name__),
            {'cls': self.__class__.__name__}
        )

    def joyRide(self):
        
        self._gyroMovement.move_forward_cm(50, (0, 100))

        input()

        self._gyroMovement.move_forward_cm(50, (0, -100))

        input()

        self._gyroMovement.move_forward_cm(50, (100, 100))

        input()

        self._gyroMovement.move_forward_cm(50, (-100, 0))

        input()

        self._gyroMovement.move_forward_cm(50, (0, -100))

        input()
        
        # while True:
        #     self.goToBall(obj=enum.Object.BlueGoal)

if __name__ == "__main__":
    j = Ride(args)
    j.joyRide()

