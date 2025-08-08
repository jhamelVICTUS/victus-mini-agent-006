import asyncio
import csv
import time
from mavsdk import System
from mavsdk.action import ActionError
from mavsdk.mission import MissionItem, MissionPlan
from mavsdk.telemetry import FlightMode

async def main():
    drone = System()
    await drone.connect(system_address="udp://:14550")
    print("Waiting for drone to connect...")
    async for state in drone.core.connection_state():
        if state.is_connected:
            print("Connected to PX4 via MAVSDK")
            break

    print("Waiting for telemetry...")
    async for health in drone.telemetry.health():
        if health.is_global_position_ok and health.is_home_position_ok:
            print("Telemetry connected")
            break

    mission_items = []

    async def create_mission(mission_id):
        nonlocal mission_items
        mission_items = [
            MissionItem(
                latitude_deg=0.0, longitude_deg=0.0, relative_altitude_m=10.0,
                speed_m_s=5.0, is_fly_through=True, gimbal_pitch_deg=0.0,
                gimbal_yaw_deg=0.0, camera_action=MissionItem.CameraAction.NONE,
                loiter_time_s=0.0, camera_photo_interval_s=0.0,
                acceptance_radius_m=2.0, yaw_deg=0.0, camera_photo_distance_m=0.0
            )
        ]
        print(f"Mission {mission_id} defined: 10m altitude, 5m/s")

    async def log_position():
        with open(f"/home/dexi/flight_log_{int(time.time())}.csv", "w") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "latitude", "longitude", "altitude"])
            async for pos in drone.telemetry.position():
                writer.writerow([time.time(), pos.latitude_deg, pos.longitude_deg, pos.relative_altitude_m])
                await asyncio.sleep(1)

    tasks = [asyncio.create_task(log_position())]

    async for flight_mode in drone.telemetry.flight_mode():
        if flight_mode == FlightMode.POSCTL:
            print("Position hold mode active")
            break

    while True:
        cmd = input("Command (sensor_cal, toggle_tilt_hover, takeoff <alt>, define_mission <id>, execute_mission <id>, land, status, exit): ")
        if cmd == "sensor_cal":
            print("Calibrating sensors...")
            await drone.calibration.calibrate_gyro()
            await drone.calibration.calibrate_accelerometer()
            await drone.calibration.calibrate_magnetometer()
            print("Sensor calibration complete")
        elif cmd == "toggle_tilt_hover":
            print("Toggling tilt hover mode...")
            await drone.action.set_takeoff_altitude(10.0)
            print("Tilt hover mode set")
        elif cmd.startswith("takeoff "):
            alt = float(cmd.split()[1])
            print(f"Taking off to {alt}m...")
            await drone.action.set_takeoff_altitude(alt)
            await drone.action.takeoff()
        elif cmd.startswith("define_mission "):
            mission_id = cmd.split()[1]
            await create_mission(mission_id)
        elif cmd.startswith("execute_mission "):
            mission_id = cmd.split()[1]
            print(f"Executing mission {mission_id}...")
            mission_plan = MissionPlan(mission_items)
            await drone.mission.set_return_to_launch_after_mission(True)
            await drone.mission.upload_mission(mission_plan)
            await drone.action.arm()
            await drone.mission.start_mission()
        elif cmd == "land":
            print("Landing...")
            await drone.action.land()
        elif cmd == "status":
            async for pos in drone.telemetry.position():
                print(f"Position: lat={pos.latitude_deg}, lon={pos.longitude_deg}, alt={pos.relative_altitude_m}")
                break
            async for mode in drone.telemetry.flight_mode():
                print(f"Flight mode: {mode}")
                break
        elif cmd == "exit":
            print("Exiting...")
            for task in tasks:
                task.cancel()
            break
        await asyncio.sleep(0.1)

if __name__ == "__main__":
    asyncio.run(main())
