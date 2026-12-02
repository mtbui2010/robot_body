# Shared robot commands: include this from a robot repo's thin Makefile AFTER setting its variables (docs/makefile.md).
#   make run|terminate|status|logs            no SIM = the REAL robot: runs the repo's REAL_RUN / REAL_TERMINATE / REAL_STATUS / REAL_LOGS
#   make run|terminate|status|logs SIM=<mode> the simulator of that mode (one of SIM_MODES)
#   make sim|sim-terminate|sim-status|sim-logs the same with SIM=SIM_DEFAULT unless SIM is given
# A sim is chosen ONLY by SIM or by a sim-* goal: ROS_DISTRO never implies one. Wrong SIM / ROS_DISTRO stops with the valid values.
# Robot repo sets: ROBOT, SIM_MODES, SIM_CONTAINER, SIM_CMD_<mode> (what serves the mode in the container) and, for the real robot,
# REAL_RUN ... REAL_LOGS; optional: SIM_DEFAULT (mujoco), SLOT or PROFILE_FILE (slot from the profile), ROS_DISTRO(S), SIM_OWN_MODES.
# A mode in SIM_OWN_MODES brings its own run-<mode>, terminate-<mode>, status-<mode>, logs-<mode> targets (no container needed).
ROBOT_MK_DIR := $(dir $(lastword $(MAKEFILE_LIST)))
# the guarded container call (IS_RUNNING, SIM_GUARDED, DOCKER) is available to the robot repo's own mode files
include $(ROBOT_MK_DIR)sim_guard.mk

SIM_MODES ?=
SIM_DEFAULT ?= mujoco
SIM_OWN_MODES ?=
ROS_DISTRO ?= humble
ROS_DISTROS ?= humble jazzy
RUN_GOALS := run terminate status logs
SIM_GOALS := sim sim-terminate sim-status sim-logs
NO_LAUNCHER := real robot: no launcher wired yet (needs robot_body HardwareBackend transport); use SIM=<modes> or make sim

# which sim: SIM if given, else SIM_DEFAULT for a sim-* goal, else none (= the real robot)
SIM_SEL := $(strip $(SIM))
ifeq ($(SIM_SEL),)
  SIM_SEL := $(if $(filter $(SIM_GOALS),$(MAKECMDGOALS)),$(SIM_DEFAULT))
endif
override SIM := $(SIM_SEL)

# checks run only for the goals of this file, so `make help` and robot-only goals work with any value
ifneq ($(filter $(RUN_GOALS) $(SIM_GOALS),$(MAKECMDGOALS)),)
  ifeq ($(SIM),)
    # the real robot: each goal needs its own hook; without it nothing runs (no docker, no port, no kill)
    $(if $(filter run,$(MAKECMDGOALS)),$(if $(REAL_RUN),,$(error $(NO_LAUNCHER))))
    $(if $(filter terminate,$(MAKECMDGOALS)),$(if $(REAL_TERMINATE),,$(error $(NO_LAUNCHER))))
    $(if $(filter status,$(MAKECMDGOALS)),$(if $(REAL_STATUS),,$(error $(NO_LAUNCHER))))
    $(if $(filter logs,$(MAKECMDGOALS)),$(if $(REAL_LOGS),,$(error $(NO_LAUNCHER))))
  else
    ifeq ($(filter $(SIM),$(SIM_MODES)),)
      $(error unknown SIM=$(SIM): valid: $(SIM_MODES)$(if $(filter isaac isaaclab,$(SIM)), (spelled issac in this repo)))
    endif
    ifeq ($(filter $(ROS_DISTRO),$(ROS_DISTROS)),)
      $(error unknown ROS_DISTRO=$(ROS_DISTRO): valid: $(ROS_DISTROS))
    endif
  endif
endif

.PHONY: $(RUN_GOALS) $(SIM_GOALS)
sim: run
sim-terminate: terminate
sim-status: status
sim-logs: logs

ifeq ($(SIM),)
# real robot: the repo's own commands
run:
	@$(REAL_RUN)
terminate:
	@$(REAL_TERMINATE)
status:
	@$(REAL_STATUS)
logs:
	@$(REAL_LOGS)
else ifneq ($(filter $(SIM),$(SIM_OWN_MODES)),)
# a mode with its own targets (run-<mode> ...) written by the robot repo
run: run-$(SIM)
terminate: terminate-$(SIM)
status: status-$(SIM)
logs: logs-$(SIM)
else
# a container mode: sim_ctl.mk (terminate by port, ours only -> ensure container -> start), under the prefix simctl-
CTL_PREFIX := simctl-
SIM_CMD ?= $(SIM_CMD_$(SIM))
# the slot comes from the profile file unless the robot repo gives SLOT itself
ifneq ($(and $(PROFILE_FILE),$(filter undefined,$(origin SLOT))),)
  SLOT_ARG := --profile $(PROFILE_FILE)
endif
include $(ROBOT_MK_DIR)sim_ctl.mk
# explicit order, so `make -j` cannot start the sim before the port is cleared (the same order as simctl-run lists them)
simctl-ensure: simctl-terminate
simctl-start: simctl-ensure
run: simctl-run
terminate: simctl-terminate
status: simctl-status
logs: simctl-logs
endif
