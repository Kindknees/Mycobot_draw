from pymycobot import MyCobot280

from pymycobot import PI_PORT, PI_BAUD # When using the Raspberry Pi version of mycobot, you can reference these two variables to initialize MyCobot. If not, you can leave this line of code blank
import time

mc = MyCobot280("COM3", 1000000)
# Power off the robot and relax the joints
time.sleep(2)
mc.release_all_servos()