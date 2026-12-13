PYTHON ?= python3
export PYTHONPATH := $(CURDIR)/src
.PHONY: test demo audit verify-qemu record codelab
test:
	$(PYTHON) -m unittest discover -s tests -v
demo:
	$(PYTHON) -m qnx_rt_audit.verify run --mode auto
audit:
	$(PYTHON) -m qnx_rt_audit scan examples/rt-motor-controller/broken
verify-qemu:
	$(PYTHON) -m qnx_rt_audit.verify run --mode qemu
record: verify-qemu
codelab:
	$(PYTHON) -m http.server 8080 --bind 127.0.0.1 --directory codelab
