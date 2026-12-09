/* holdopen MODE FILE SECONDS: keep FILE open (r = read, m = read + mmap, a = append, writes nothing). */
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <unistd.h>
int main(int argc, char **argv) {
    if (argc != 4) return 2;
    int fd = open(argv[2], argv[1][0] == 'a' ? O_WRONLY | O_APPEND : O_RDONLY);
    if (fd < 0) { perror("open"); return 1; }
    if (argv[1][0] == 'm') {
        void *p = mmap(NULL, 4096, PROT_READ, MAP_PRIVATE, fd, 0);
        if (p == MAP_FAILED) { perror("mmap"); return 1; }
        close(fd);                      /* only the mapping is left, as mdworker leaves it */
    }
    sleep((unsigned)atoi(argv[3]));
    return 0;
}
