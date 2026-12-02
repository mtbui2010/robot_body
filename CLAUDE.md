# robot_base

- Purpose: Robot prototype shared by the sim and the real robot: RobotProfile (data), SimBackend interface (MuJoCo, Isaac, symbolic), shared sim-service core, ports and run conventions; kcare and aiworker build on it
- Tests: `make test` (must be green before any change is called done)
- Code: `robot_base/`; tests: `tests/`
- Do not edit an existing test to make it pass; ask first.
