# Changelog

## run-summary branch (not merged)
- New `mk/run_verdict.mk`, `robot_body/ports/verdict.py`, `relay.py`, `view_probe.sh`: `make run` of a robot repo ends with
  `RUNNING` / `FINISHED` / `FAILED` after checking the ports or the process (docs/makefile.md "The run verdict").
  A repo that does not include the new file behaves as before.
