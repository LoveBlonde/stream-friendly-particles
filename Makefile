all: src/particles.so
src/particles.so: src/particles.c
	$(CC) -O3 -ffast-math -shared -fPIC $< -o $@ -lm
