#!/usr/bin/env python3

import time
import sys
import random
import termios
import tty
import select

try:
    import lgpio
except ImportError:
    print("Грешка: lgpio не е пронајден. Инсталирај со: sudo apt install python3-lgpio")
    sys.exit(1)

class TwoWheelRobot:
    def __init__(self):
        self.handle = lgpio.gpiochip_open(0)

        self.EN_A = 18
        self.IN1 = 23
        self.IN2 = 24

        self.EN_B = 19
        self.IN3 = 25
        self.IN4 = 8

        self.TRIG = 17
        self.ECHO = 27

        self.PWM_FREQ = 1000

        self.MAX_SPEED = 100
        self.speed = 70
        self.obstacle_distance = 30

        motor_pins = [self.EN_A, self.IN1, self.IN2,
                      self.EN_B, self.IN3, self.IN4]
        for pin in motor_pins:
            lgpio.gpio_claim_output(self.handle, pin)
            lgpio.gpio_write(self.handle, pin, 0)

        lgpio.gpio_claim_output(self.handle, self.TRIG)
        lgpio.gpio_claim_input(self.handle, self.ECHO)
        lgpio.gpio_write(self.handle, self.TRIG, 0)

        print("Роботот е успешно иницијализиран со lgpio!")

    def _set_motor(self, en_pin, in1_pin, in2_pin, speed):
        speed = max(-self.MAX_SPEED, min(self.MAX_SPEED, speed))
        duty_cycle = abs(speed)

        if speed > 0:
            lgpio.gpio_write(self.handle, in1_pin, 1)
            lgpio.gpio_write(self.handle, in2_pin, 0)
        elif speed < 0:
            lgpio.gpio_write(self.handle, in1_pin, 0)
            lgpio.gpio_write(self.handle, in2_pin, 1)
        else:
            lgpio.gpio_write(self.handle, in1_pin, 0)
            lgpio.gpio_write(self.handle, in2_pin, 0)

        if duty_cycle > 0:
            lgpio.tx_pwm(self.handle, en_pin, self.PWM_FREQ, duty_cycle)
        else:
            lgpio.tx_pwm(self.handle, en_pin, 0, 0)

    def set_left_motor(self, speed):
        self._set_motor(self.EN_A, self.IN1, self.IN2, speed)

    def set_right_motor(self, speed):
        self._set_motor(self.EN_B, self.IN3, self.IN4, speed)

    def move_forward(self, speed=None):
        if speed is None:
            speed = self.speed
        self.set_left_motor(speed)
        self.set_right_motor(speed)
        print(f"Движење напред со брзина {speed}")

    def move_backward(self, speed=None):
        if speed is None:
            speed = self.speed
        self.set_left_motor(-speed)
        self.set_right_motor(-speed)
        print(f"Движење назад со брзина {speed}")

    def turn_left(self, speed=None):
        if speed is None:
            speed = self.speed
        self.set_left_motor(-speed)
        self.set_right_motor(speed)
        print(f"Вртење лево со брзина {speed}")

    def turn_right(self, speed=None):
        if speed is None:
            speed = self.speed
        self.set_left_motor(speed)
        self.set_right_motor(-speed)
        print(f"Вртење десно со брзина {speed}")

    def stop(self):
        self.set_left_motor(0)
        self.set_right_motor(0)
        print("Роботот запре")

    def get_distance(self):
        try:
            lgpio.gpio_write(self.handle, self.TRIG, 1)
            time.sleep(0.00001)
            lgpio.gpio_write(self.handle, self.TRIG, 0)

            pulse_start = time.time()
            pulse_end = time.time()
            timeout = time.time() + 1.0

            while lgpio.gpio_read(self.handle, self.ECHO) == 0:
                pulse_start = time.time()
                if time.time() > timeout:
                    return -1

            while lgpio.gpio_read(self.handle, self.ECHO) == 1:
                pulse_end = time.time()
                if time.time() > timeout:
                    return -1

            pulse_duration = pulse_end - pulse_start
            distance = pulse_duration * 17150
            return round(distance, 2)

        except Exception as e:
            print(f"Грешка со ултразвучниот сензор: {e}")
            return -1

    def avoid_obstacle(self):
        print("Пречка детектирана! Се избегнува...")
        self.stop()
        time.sleep(0.2)

        self.move_backward(50)
        time.sleep(0.5)
        self.stop()
        time.sleep(0.2)

        if random.choice([True, False]):
            self.turn_left(60)
        else:
            self.turn_right(60)
        time.sleep(0.8)

        self.stop()
        time.sleep(0.2)
        self.move_forward(50)

    def autonomous_mode(self):
        print("\n=== АВТОНОМЕН РЕЖИМ СТАРТУВАН ===")
        print("Притисни Ctrl+C за стоп.")
        try:
            while True:
                distance = self.get_distance()
                if 0 < distance < self.obstacle_distance:
                    print(f"\nПречка на {distance}cm!")
                    self.avoid_obstacle()
                else:
                    self.move_forward(self.speed)
                time.sleep(0.05)
        except KeyboardInterrupt:
            print("\nАвтономниот режим е прекинат.")
        finally:
            self.stop()

    def cleanup(self):
        self.stop()
        lgpio.gpiochip_close(self.handle)
        print("GPIO исчистен.")


def getch():
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    return ch

class KeyboardControl:
    def __init__(self, robot):
        self.robot = robot
        self.running = True

    def print_controls(self):
        print("\n" + "=" * 50)
        print("         КОНТРОЛИ ЗА РОБОТ")
        print("=" * 50)
        print("  W  - Напред")
        print("  S  - Назад")
        print("  A  - Лево")
        print("  D  - Десно")
        print("  =  - Зголеми брзина")
        print("  -  - Намали брзина")
        print("  SPACE - Стоп")
        print("  M  - Автономен режим")
        print("  R  - Прикажи дистанца")
        print("  Q  - Излез")
        print("=" * 50)
        print(f"Тековна брзина: {self.robot.speed}")
        print("=" * 50 + "\n")
        print("Контролите се активни – притисни копчиња веднаш!")

    def run(self):
        self.print_controls()
        try:
            while self.running:
                ch = getch().lower()
                if ch == 'w':
                    self.robot.move_forward()
                elif ch == 's':
                    self.robot.move_backward()
                elif ch == 'a':
                    self.robot.turn_left()
                elif ch == 'd':
                    self.robot.turn_right()
                elif ch == '=':
                    self.robot.speed = min(100, self.robot.speed + 10)
                    print(f"Брзината е зголемена на {self.robot.speed}")
                elif ch == '-':
                    self.robot.speed = max(0, self.robot.speed - 10)
                    print(f"Брзината е намалена на {self.robot.speed}")
                elif ch == ' ':
                    self.robot.stop()
                elif ch == 'm':
                    print("Премин во автономен режим...")
                    self.running = False
                    return True
                elif ch == 'r':
                    dist = self.robot.get_distance()
                    if dist > 0:
                        print(f"Дистанца: {dist} cm")
                    else:
                        print("Грешка со сензорот!")
                elif ch == 'q':
                    print("Излез...")
                    self.running = False
                    return False
                else:
                    pass
        except KeyboardInterrupt:
            print("\nКонтролата е прекината.")
            return False
        return False


def main():
    robot = None
    try:
        robot = TwoWheelRobot()

        print("\nТестирање на ултразвучен сензор...")
        for i in range(3):
            dist = robot.get_distance()
            if dist > 0:
                print(f"Тест {i+1}: Дистанца = {dist} cm")
            else:
                print(f"Тест {i+1}: Грешка!")
            time.sleep(1)

        while True:
            print("\n" + "=" * 40)
            print("        МЕНИ ЗА КОНТРОЛА")
            print("=" * 40)
            print("1. Контрола со тастатура")
            print("2. Автономен режим")
            print("3. Тест на сензор")
            print("4. Излез")
            print("=" * 40)
            choice = input("\nИзбери (1-4): ")

            if choice == '1':
                kbd = KeyboardControl(robot)
                switch_to_auto = kbd.run()
                if switch_to_auto:
                    robot.autonomous_mode()
            elif choice == '2':
                robot.autonomous_mode()
            elif choice == '3':
                print("Притисни Ctrl+C за стоп.")
                try:
                    while True:
                        dist = robot.get_distance()
                        if dist > 0:
                            print(f"Дистанца: {dist:6.2f} cm", end="\r")
                        else:
                            print("Грешка!     ", end="\r")
                        time.sleep(0.2)
                except KeyboardInterrupt:
                    print("\nТестот е прекинат.")
            elif choice == '4':
                break
            else:
                print("Невалиден избор!")

    except Exception as e:
        print(f"Грешка: {e}")
    finally:
        if robot:
            robot.cleanup()

if __name__ == "__main__":
    main()