# Decommissioning Robot GUI

ROS 2 integration GUI prototype for a snake-like robot.

## Current stage
This is a **standalone UI prototype**. It does not connect to ROS 2 or control the robot yet.
Buttons simulate UI state only. Emergency-stop and restart actions are not sent to hardware.

## Requirements
- Ubuntu
- Python 3
- PySide6

Install PySide6 in a suitable Python environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install PySide6
```

If your ROS 2 installation uses the system Python, do not assume a virtual environment will be compatible with ROS 2 Python packages. For this UI-only prototype, the virtual environment is fine. Later, we can choose the environment based on the ROS 2 distro.

## Run
```bash
python main.py
```

## Planned next steps
1. Confirm the GUI layout with the team.
2. Identify existing camera, LiDAR, IMU and sequence-state topics/interfaces.
3. Add ROS 2 subscriptions and control interfaces.
4. Implement safe restart through the team's actual process manager/launch setup.
