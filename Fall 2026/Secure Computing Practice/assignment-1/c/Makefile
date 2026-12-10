CC = gcc
CFLAGS = -Wall -Wextra -std=gnu11 -pedantic

TARGETS = server client

.PHONY: all clean

all: $(TARGETS)

server: src/server.c
	$(CC) $(CFLAGS) src/server.c -o server

client: src/client.c
	$(CC) $(CFLAGS) src/client.c -o client

clean:
	rm -f $(TARGETS) fileUpper.txt fileChar.txt
