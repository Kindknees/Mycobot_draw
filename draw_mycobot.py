import time
from pymycobot.mycobot280 import MyCobot280
import math
import copy
import argparse

class draw_mycobot():
    def __init__(self, draw_speed=20, max_step=3.0, paint_z=65, 
                 move_z=73, offset_z=0.11):
        self.gcode_path = None
        
        self.MAX_STEP = max_step  # 線段細分長度 (mm)
        self.PAINT_Z = paint_z    # 預設下筆高度
        self.MOVE_Z = move_z     # 抬筆移動高度
        self.DRAW_SPEED = draw_speed
        self.OFFSET_Z = offset_z  # 每與x=250差距1毫米，z就應該矯正多下降幾毫米

        self.mc = MyCobot280("COM3", 1000000)
        time.sleep(0.5)
    
    def position(self):
        self.mc.send_angles([16.78, 0.87, -94.04, -87.01, -150, 89.29], 50)
        while (self.mc.is_moving()):
            time.sleep(0.5)

        coords = self.mc.get_coords()
        coords = self.mc.get_coords()

        if coords == -1:
            raise ValueError("Cannot connect to mycobot! Please try again")

        coords[0] = 250
        coords[1] = 0
        coords[2] = 70
        self.mc.send_coords(coords=coords, speed=20)

        _ = input("Please put the pen to touch the paper. If you have already put it, please press enter")

        coords = self.mc.get_coords()
        coords = self.mc.get_coords()
        print (f"current coords:{coords}")

    def subdivide_line(self, p_start, p_end):
        step_size = self.MAX_STEP
        dist = math.sqrt((p_end[0]-p_start[0])**2 + (p_end[1]-p_start[1])**2 + (p_end[2]-p_start[2])**2)
        
        if dist <= step_size:
            return [p_end]
        
        num_segments = int(math.ceil(dist / step_size))
        points = []
        for i in range(1, num_segments + 1):
            ratio = i / num_segments
            x = p_start[0] + (p_end[0] - p_start[0]) * ratio
            y = p_start[1] + (p_end[1] - p_start[1]) * ratio
            z = p_start[2] + (p_end[2] - p_start[2]) * ratio
            rx, ry, rz = p_end[3], p_end[4], p_end[5]
            points.append([x, y, z, rx, ry, rz])
            
        return points
    
    def subdivide_arc(self, p_start, p_end, center_offset, direction):
        step_size = self.MAX_STEP
        x_s, y_s = p_start[0], p_start[1]
        x_e, y_e = p_end[0], p_end[1]
        
        cx = x_s + center_offset[0]
        cy = y_s + center_offset[1]
        
        radius = math.sqrt(center_offset[0]**2 + center_offset[1]**2)
        
        if radius < 0.1:
            return [p_end]

        angle_s = math.atan2(y_s - cy, x_s - cx)
        angle_e = math.atan2(y_e - cy, x_e - cx)
        
        angle_diff = angle_e - angle_s
        
        if direction == 'G03':
            if angle_diff <= 0:
                angle_diff += 2 * math.pi
                
        elif direction == 'G02': 
            if angle_diff >= 0:
                angle_diff -= 2 * math.pi
                
        arc_length = abs(angle_diff * radius)
        num_segments = int(math.ceil(arc_length / step_size))
        
        if num_segments == 0:
            num_segments = 1
            
        points = []
        rx, ry, rz = p_start[3], p_start[4], p_start[5] 
        z = p_start[2]
        
        for i in range(1, num_segments + 1):
            ratio = i / num_segments
            current_angle = angle_s + angle_diff * ratio
            
            new_x = cx + radius * math.cos(current_angle)
            new_y = cy + radius * math.sin(current_angle)
            
            points.append([new_x, new_y, z, rx, ry, rz])
            
        if points:
            points[-1][0] = x_e
            points[-1][1] = y_e

        return points
    
    def process_gcode(self):

        current_coords = self.mc.get_coords()
        current_coords = self.mc.get_coords()    # 要寫兩次，機器手臂才會成功回傳，不知道為什麼

        last_coords = copy.deepcopy(current_coords)
        last_coords[2] = self.MOVE_Z 
        
        final_coords_list = []

        with open(self.gcode_path, 'r') as file:
            for line in file:
                line = line.strip()
                if not line: continue
                command_parts = line.split()
                if not command_parts: continue
                
                cmd_type = command_parts[0].upper()
                if cmd_type == "(FOOTER)":  # 結束，讀完所有gcode了
                    break
                if cmd_type not in ['G00', 'G01', 'G02', 'G03']:
                    continue

                target_coords = copy.deepcopy(last_coords)
                current_params = {'X': None, 'Y': None, 'Z': None, 'I': 0.0, 'J': 0.0}
                
                for part in command_parts[1:]:
                    header = part[0].upper()
                    try:
                        val = float(part[1:])
                        current_params[header] = val
                    except ValueError:
                        pass

                if current_params['X'] is not None: target_coords[0] = current_params['X']
                if current_params['Y'] is not None: target_coords[1] = current_params['Y']
                
                if cmd_type == 'G00':
                    target_coords[2] = self.MOVE_Z 
                    if abs(last_coords[2] - self.PAINT_Z) < 1.0: # 如果上一步還在畫畫，需要先抬筆才可以移動
                        lift_point = copy.deepcopy(last_coords)
                        lift_point[2] = self.MOVE_Z
                        final_coords_list.append(lift_point)
                        last_coords = lift_point
                    final_coords_list.append(target_coords)
                    
                elif cmd_type == 'G01':
                    target_coords[2] = self.PAINT_Z - (250 - target_coords[0]) * self.OFFSET_Z
                    if target_coords[0] < 170:  # 如果x <170，再將高度減2
                        target_coords[2] -= 3
                    sub_points = self.subdivide_line(last_coords, target_coords)
                    final_coords_list.extend(sub_points)
                    final_coords_list.append(target_coords)

                elif cmd_type in ['G02', 'G03']:
                    target_coords[2] = self.PAINT_Z 
                    center_offset = [current_params['I'], current_params['J']]
                    arc_points = self.subdivide_arc(last_coords, target_coords, center_offset, cmd_type)
                    for point in arc_points:
                        point[2] = self.PAINT_Z - (250 - point[0]) * self.OFFSET_Z
                        if point[0] < 155:
                            point[2] -= 2
                    final_coords_list.extend(arc_points)

                last_coords = target_coords        

        return final_coords_list
    
    def draw(self, gcode_path):
        self.gcode_path = gcode_path
        self.mc.set_fresh_mode(0)
        time.sleep(0.5)
        self.mc.send_angles([16.78, 0.87, -94.04, -87.01, -150, 89.29], 50)
        while (self.mc.is_moving()):
            time.sleep(0.5)
        time.sleep(1)

        print(f"Processing {self.gcode_path}...")
        coords_data = self.process_gcode()

        print(f"Total points to execute: {len(coords_data)}")

        if len(coords_data) > 0:
            start_pt = coords_data[0]
            self.mc.send_coords([start_pt[0], start_pt[1], self.MOVE_Z, start_pt[3], start_pt[4], start_pt[5]], 
                                speed=50, mode=0)
            time.sleep(2)

        for i, coord in enumerate(coords_data):
            self.mc.send_coords(coord, self.DRAW_SPEED, mode=0)
            print(f"point {i}: {coord}") 
            
            while self.mc.is_moving():
                time.sleep(0.1)
            time.sleep(0.1)
                
            info = self.mc.get_error_information()
            if info:
                print(f"Error at point {i}: {info}")
                self.mc.clear_error_information()

        # with open ("flower.txt", mode="w") as f:
        #         for coords in coords_data:
        #             f.write(str(coords))
        #             f.write("\n")


        print("Finished!")
        self.mc.send_angles([16.78, 0.87, -94.04, -87.01, -150, 89.29], 50)