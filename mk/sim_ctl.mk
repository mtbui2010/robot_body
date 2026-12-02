# Sim control fragment: make -f mk/sim_ctl.mk run|terminate|status|logs  (include it from a robot repo Makefile)
# The robot repo sets: SIM_CONTAINER (required), SIM_CMD (command that serves the sim inside the container),
# and optionally ROBOT, SLOT (default 0), ROS_DISTRO (default humble). Containers belong to the robot repo.
SIM_CONTAINER ?=
ROBOT ?= robot
SLOT ?= 0
ROS_DISTRO ?= humble
SIM_CMD ?=
LOG_LINES ?= 100
PY ?= python3
BODY_DIR := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))..)
PORTS := PYTHONPATH=$(BODY_DIR) $(PY) -m robot_body.ports
RUN_PORT ?= $(shell $(PORTS) show --slot $(SLOT) --distro $(ROS_DISTRO) --field api)
ROS_DOMAIN ?= $(shell $(PORTS) show --slot $(SLOT) --distro $(ROS_DISTRO) --field ros_domain)
SIM_MARKER ?= ROBOT_BODY_SIM=$(ROBOT)-$(ROS_DISTRO)
TERMINATE_PREFIX ?=
RUN_DIR ?= run
TOKEN_FILE ?= $(RUN_DIR)/$(ROBOT)-$(ROS_DISTRO).token
OWNER := env PYTHONPATH=$(BODY_DIR) $(PY) -m robot_body.ports.owner
$(if $(SIM_CONTAINER),,$(error SIM_CONTAINER is not set: the robot repo names its container))
.PHONY: run terminate ensure start status logs

# run = terminate (by port, ours only) -> ensure the container is up -> start the sim in it
run: terminate ensure start

terminate:
	@echo "terminate: port $(RUN_PORT) (only a process with $(SIM_MARKER))"
	$(TERMINATE_PREFIX) $(OWNER) terminate --port $(RUN_PORT) --marker '$(SIM_MARKER)' --token-file $(TOKEN_FILE)

ensure:
	@echo "ensure: container $(SIM_CONTAINER) is running (the robot repo brings it up)"
	docker inspect -f '{{.State.Running}}' $(SIM_CONTAINER) | grep -q true

start:
	@echo "start: $(SIM_CMD) in $(SIM_CONTAINER), ROS domain $(ROS_DOMAIN), marker $(SIM_MARKER)"
	@test -n '$(SIM_CMD)' || { echo "SIM_CMD is not set"; exit 1; }
	$(OWNER) newtoken --file $(TOKEN_FILE)
	docker exec -d -e '$(SIM_MARKER)' -e ROBOT_BODY_LAUNCH=$$(cat $(TOKEN_FILE)) -e ROS_DOMAIN_ID=$(ROS_DOMAIN) $(SIM_CONTAINER) $(SIM_CMD)

status:
	docker ps --filter name=^$(SIM_CONTAINER)$$ --format '{{.Names}} {{.Status}}'
	@echo "api port $(RUN_PORT), ROS domain $(ROS_DOMAIN)"

logs:
	docker logs --tail $(LOG_LINES) $(SIM_CONTAINER)
