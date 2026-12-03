# Shared robot commands: include this from a robot repo's thin Makefile AFTER setting its variables (docs/makefile.md).
#   make terminate <port> [<port>...]          stop whatever listens on those TCP ports (any robot, real or sim; PORT=<n> also works; no default)
#   make run|status|logs                      no SIM = the REAL robot: runs the repo's REAL_RUN / REAL_STATUS / REAL_LOGS
#   make run|status|logs SIM=<mode>           the simulator of that mode (one of SIM_MODES)
#   make sim|sim-status|sim-logs              the same with SIM=SIM_DEFAULT unless SIM is given (sim-terminate = terminate)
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
RUN_GOALS := run status logs
SIM_GOALS := sim sim-status sim-logs
TERMINATE_GOALS := terminate sim-terminate
# terminate takes port numbers as extra goals (`make terminate 8202 8209`); PORT=<n> is an alias. No catch-all `%:` rule,
# so a typo like `make instal` still fails: only the numeric goals get a no-op target.
is_digits = $(if $(strip $(1)),$(if $(strip $(subst 0,,$(subst 1,,$(subst 2,,$(subst 3,,$(subst 4,,$(subst 5,,$(subst 6,,$(subst 7,,$(subst 8,,$(subst 9,,$(1)))))))))))),,yes))
TERMINATE_EXTRA := $(if $(filter $(TERMINATE_GOALS),$(MAKECMDGOALS)),$(filter-out $(TERMINATE_GOALS),$(MAKECMDGOALS)))
TERMINATE_BAD := $(strip $(foreach g,$(TERMINATE_EXTRA),$(if $(call is_digits,$(g)),,$(g))))
$(if $(TERMINATE_BAD),$(error terminate takes port numbers, not: $(TERMINATE_BAD)))
$(foreach p,$(TERMINATE_EXTRA),$(eval .PHONY: $(p))$(eval $(p):;@:))
# lazy (=): a repo may compute PORT late from SIM; only the terminate recipe reads it.
# Only a PORT the user gave (command line or environment) counts: a repo default (PORT ?= n) is never a terminate port
TERMINATE_PORTS = $(strip $(TERMINATE_EXTRA) $(if $(filter command line environment override,$(origin PORT)),$(PORT)))
# SIM_MODES joined with | so the refusal names the robot's own modes
EMPTY :=
SPACE := $(EMPTY) $(EMPTY)
NO_LAUNCHER := real robot: no launcher wired yet (needs robot_body HardwareBackend transport); use SIM=<$(subst $(SPACE),|,$(strip $(SIM_MODES)))> or make sim

# which sim: SIM if given, else SIM_DEFAULT for a sim-* goal, else none (= the real robot)
SIM_SEL := $(strip $(SIM))
ifeq ($(SIM_SEL),)
  SIM_SEL := $(if $(filter $(SIM_GOALS),$(MAKECMDGOALS)),$(SIM_DEFAULT))
endif
override SIM := $(SIM_SEL)

# a SIM that is not a valid mode stops for ANY goal (also `make help SIM=x`), before the container branch is chosen
# (except `make terminate`: it ignores SIM, so a stray SIM=x does not block it)
TERMINATE_ONLY := $(and $(MAKECMDGOALS),$(filter $(TERMINATE_GOALS),$(MAKECMDGOALS)))
ifneq ($(and $(SIM),$(if $(TERMINATE_ONLY),,yes)),)
  ifeq ($(filter $(SIM),$(SIM_MODES)),)
    $(error unknown SIM=$(SIM): valid: $(SIM_MODES)$(if $(filter isaac isaaclab,$(SIM)), (spelled issac in this repo)))
  endif
endif

# the other checks run only for the goals of this file, so `make help` and robot-only goals work with any ROS_DISTRO
ifneq ($(filter $(RUN_GOALS) $(SIM_GOALS),$(MAKECMDGOALS)),)
  ifeq ($(SIM),)
    # the real robot: each goal needs its own hook; without it nothing runs (no docker, no port, no kill)
    $(if $(filter run,$(MAKECMDGOALS)),$(if $(REAL_RUN),,$(error $(NO_LAUNCHER))))
    $(if $(filter status,$(MAKECMDGOALS)),$(if $(REAL_STATUS),,$(error $(NO_LAUNCHER))))
    $(if $(filter logs,$(MAKECMDGOALS)),$(if $(REAL_LOGS),,$(error $(NO_LAUNCHER))))
  else
    ifeq ($(filter $(ROS_DISTRO),$(ROS_DISTROS)),)
      $(error unknown ROS_DISTRO=$(ROS_DISTRO): valid: $(ROS_DISTROS))
    endif
  endif
endif

.PHONY: $(RUN_GOALS) $(SIM_GOALS) $(TERMINATE_GOALS)

# terminate: the same for every robot, mode and distro. It stops WHATEVER listens on PORT (no marker or token check:
# the owner's explicit rule), so PORT is required and has no default. `run` keeps its own, safer restart (simctl-terminate
# and the robot repo's terminate-<mode>); those targets never depend on this goal.
TERMINATE_PY ?= $(or $(PY),python3)
TERMINATE_BODY_DIR := $(abspath $(ROBOT_MK_DIR)..)
TERMINATE_TOOL := env PYTHONPATH=$(TERMINATE_BODY_DIR) $(TERMINATE_PY) -m robot_body.ports.owner kill
sim-terminate: terminate
terminate:
	@ports="$(TERMINATE_PORTS)"; \
	[ -n "$$ports" ] || { echo "usage: make terminate <port> [<port>...]   (or PORT=<n>; nothing was stopped)" >&2; exit 2; }; \
	for p in $$ports; do \
	  case $$p in ''|*[!0-9]*) echo "terminate: '$$p' is not a port number (nothing was stopped)" >&2; exit 2;; esac; \
	  { [ "$$p" -ge 1 ] && [ "$$p" -le 65535 ]; } 2>/dev/null || { echo "terminate: port $$p is outside 1..65535 (nothing was stopped)" >&2; exit 2; }; \
	done; \
	rc=0; \
	for p in $$ports; do \
	  echo "terminate: stopping whatever listens on port $$p"; \
	  $(TERMINATE_TOOL) --port $$p || rc=$$?; \
	done; \
	exit $$rc
sim: run
sim-status: status
sim-logs: logs

ifeq ($(SIM),)
# real robot: the repo's own commands
# No '@': the real robot's commands are echoed so the operator sees what runs. Each hook is turned into real recipe text
# (a tab after every newline), so a multi-line value prints exactly like a plain recipe, backslash continuations included.
# (GNU make itself folds "\<newline>" inside a `define` body when it reads the Makefile; that is make, not this file.)
# $(value) keeps the text unexpanded: $(VAR) and $$ are expanded once, when the recipe runs, as in a plain recipe.
define NL


endef
TAB := $(EMPTY)	$(EMPTY)
real_recipe = $(eval $(1):$(NL)$(TAB)$(subst $(NL),$(NL)$(TAB),$(value REAL_$(2))))
$(call real_recipe,run,RUN)
$(call real_recipe,status,STATUS)
$(call real_recipe,logs,LOGS)
else ifneq ($(filter $(SIM),$(SIM_OWN_MODES)),)
# a mode with its own targets (run-<mode> ...) written by the robot repo
run: run-$(SIM)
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
status: simctl-status
logs: simctl-logs
endif
