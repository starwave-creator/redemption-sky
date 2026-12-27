# Build the renderer, run the tests, make the package.
CFLAGS ?= -O3 -ffast-math -fopenmp -Wall -Wextra -Wno-misleading-indentation -march=x86-64-v2
LIB = src/redemption_sky/librender.so

$(LIB): native/render.c
	$(CC) $(CFLAGS) -shared -fPIC $< -o $@ -lm

test: $(LIB)
	PYTHONPATH=src python3 -m unittest discover -s tests -v

deb: $(LIB)
	packaging/build-deb.sh

.PHONY: test deb
