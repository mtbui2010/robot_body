# Sim control fragment: make -f mk/sim_ctl.mk run|terminate|status|logs  (include it from a robot repo Makefile)
# The robot repo sets: SIM_CONTAINER (required), SIM_CMD (command that serves the sim inside the container),
# and optionally ROBOT, SLOT (default 0), ROS_DISTRO (default humble). Containers belong to the robot repo.
SIM_CONTAINER ?=
ROBOT ?= robot
SLOT ?= 0
ROS_DISTRO ?= humble
SIM_CMD ?=
LOG_LINES ?= 100
# CTL_PREFIX: a prefix for the target names (mk/robot.mk uses simctl- so that run/terminate can dispatch real or sim)
CTL_PREFIX ?=
# DOCKER: the container tool (tests use echo); SLOT_ARG: how the slot is given to the ports tool (robot.mk can pass --profile FILE)
DOCKER ?= docker
SLOT_ARG ?= --slot $(SLOT)
PY ?= python3
# private name: the caller's own BODY_DIR must stay untouched (a robot finds robot_body through ROBOT_BODY_DIR)
SIM_CTL_BODY_DIR := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))..)
PORTS := PYTHONPATH=$(SIM_CTL_BODY_DIR) $(PY) -m robot_body.ports
SIM_PORT_MODE ?= $(or $(SIM),mujoco)  # which sim: the API port follows the mode (mujoco 8201, issac 8202, symbolic 8203 for slot 0)
RUN_PORT ?= $(shell $(PORTS) show $(SLOT_ARG) --distro $(ROS_DISTRO) --mode $(SIM_PORT_MODE) --field api)
ROS_DOMAIN ?= $(shell $(PORTS) show $(SLOT_ARG) --distro $(ROS_DISTRO) --field ros_domain)
SIM_MARKER ?= ROBOT_BODY_SIM=$(ROBOT)-$(ROS_DISTRO)
TERMINATE_PREFIX ?=
RUN_DIR ?= run
TOKEN_FILE ?= $(RUN_DIR)/$(ROBOT)-$(ROS_DISTRO).token
OWNER := env PYTHONPATH=$(SIM_CTL_BODY_DIR) $(PY) -m robot_body.ports.owner
$(if $(SIM_CONTAINER),,$(error SIM_CONTAINER is not set: the robot repo names its container))
.PHONY: $(addprefix $(CTL_PREFIX),run terminate ensure start status logs)

# run = terminate (by port, ours only) -> ensure the container is up -> start the sim in it
$(CTL_PREFIX)run: $(CTL_PREFIX)terminate $(CTL_PREFIX)ensure $(CTL_PREFIX)start

$(CTL_PREFIX)terminate:
	@echo "terminate: port $(RUN_PORT) (only a process with $(SIM_MARKER))"
	$(TERMINATE_PREFIX) $(OWNER) terminate --port $(RUN_PORT) --marker '$(SIM_MARKER)' --token-file $(TOKEN_FILE)

$(CTL_PREFIX)ensure:
	@echo "ensure: container $(SIM_CONTAINER) is running (the robot repo brings it up)"
	$(DOCKER) inspect -f '{{.State.Running}}' $(SIM_CONTAINER) | grep -q true

$(CTL_PREFIX)start:
	@echo "start: $(SIM_CMD) in $(SIM_CONTAINER), ROS domain $(ROS_DOMAIN), marker $(SIM_MARKER)"
	@test -n '$(SIM_CMD)' || { echo "SIM_CMD is not set"; exit 1; }
	$(OWNER) newtoken --file $(TOKEN_FILE)
	$(DOCKER) exec -d -e '$(SIM_MARKER)' -e ROBOT_BODY_LAUNCH=$$(cat $(TOKEN_FILE)) -e ROS_DOMAIN_ID=$(ROS_DOMAIN) $(SIM_CONTAINER) $(SIM_CMD)

$(CTL_PREFIX)status:
	$(DOCKER) ps --filter name=^$(SIM_CONTAINER)$$ --format '{{.Names}} {{.Status}}'
	@echo "api port $(RUN_PORT), ROS domain $(ROS_DOMAIN)"

$(CTL_PREFIX)logs:
	$(DOCKER) logs --tail $(LOG_LINES) $(SIM_CONTAINER)
