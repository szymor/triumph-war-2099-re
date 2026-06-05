/* tinf_decompress.c — Old-format deflate decompressor for MMF1.5.
 * Reads from stdin, writes to stdout.
 *
 * Input:  [decomp_size: u32 LE][deflate data...]
 * Output: [deflate_consumed: u32 LE][actual_size: u32 LE][decompressed data...]
 *
 * Compile: gcc -O2 -o tinf_decompress tinf_decompress.c tinflate.c
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>

void tinf_init();
int tinf_uncompress(void *dest, unsigned int *destLen,
                    const void *source, unsigned int sourceLen);

int main() {
    /* Read all input from stdin */
    size_t cap = 65536, len = 0;
    unsigned char *buf = (unsigned char *)malloc(cap);
    if (!buf) return 1;
    int c;
    while ((c = getchar()) != EOF) {
        if (len >= cap) {
            cap *= 2;
            unsigned char *nb = (unsigned char *)realloc(buf, cap);
            if (!nb) { free(buf); return 1; }
            buf = nb;
        }
        buf[len++] = (unsigned char)c;
    }
    if (len < 4) { free(buf); return 1; }

    tinf_init();

    unsigned int decomp_size = 0;
    decomp_size |= (unsigned int)buf[0];
    decomp_size |= (unsigned int)buf[1] << 8;
    decomp_size |= (unsigned int)buf[2] << 16;
    decomp_size |= (unsigned int)buf[3] << 24;

    int comp_size = (int)(len - 4);
    if (comp_size <= 0) { free(buf); return 1; }

    unsigned char *output = (unsigned char *)calloc(1, decomp_size + 32);
    if (!output) { free(buf); return 1; }

    unsigned int actual_size = decomp_size;
    int consumed = tinf_uncompress(output, &actual_size, buf + 4, (unsigned int)comp_size);

    /* Write consumed bytes (u32 LE) */
    putchar(consumed & 0xFF);
    putchar((consumed >> 8) & 0xFF);
    putchar((consumed >> 16) & 0xFF);
    putchar((consumed >> 24) & 0xFF);

    /* Write actual decompressed size (u32 LE) */
    putchar(actual_size & 0xFF);
    putchar((actual_size >> 8) & 0xFF);
    putchar((actual_size >> 16) & 0xFF);
    putchar((actual_size >> 24) & 0xFF);

    /* Write decompressed data */
    fwrite(output, 1, actual_size, stdout);
    fflush(stdout);

    free(output);
    free(buf);
    return 0;
}
