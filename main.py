from draw_mycobot import draw_mycobot

mc_instance = draw_mycobot(max_step=15)
mc_instance.position()  # 這段會讓手臂停留在一個點，這時候可以讓筆放入手臂，並要讓筆碰到紙
mc_instance.draw(gcode_path="./gcode/cat2.ngc")