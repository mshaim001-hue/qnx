include common.mk
all: broken fixed
broken fixed:
	mkdir -p "$(BUILD)"
	"$(QCC)" -V"$(QNX_ARCH)" -Wall -Wextra -Werror -std=c11 -D_QNX_SOURCE -DVARIANT='"$@"' "$@/controller.c" -o "$(BUILD)/$@"
.PHONY: all broken fixed
