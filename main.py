from draw_mycobot import draw_mycobot

mc_instance = draw_mycobot(max_step=15)
mc_instance.draw(gcode_path="./gcode/flower2.ngc")

