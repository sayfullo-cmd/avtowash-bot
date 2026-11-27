/*
 * core.c ni konsolda sinash uchun kichik dastur.
 * Kompilyatsiya va ishga tushirish:
 *     gcc -O2 -o demo demo.c
 *     ./demo            (Windows: demo.exe)
 */
#include <stdio.h>
#include "core.c"

int main(void)
{
    const char *names[] = {"Tashqi yuvish", "Komplekt", "Premium", "Oylik obuna"};
    int base[]          = {35000, 60000, 120000, 200000};
    int is_sub[]        = {0, 0, 0, 1};
    int extra[]         = {0, 10000, 20000};
    const char *cars[]  = {"Sedan", "Krossover", "Jip"};
    int s, c;

    printf("=== AvtoWash narxlari (birinchi buyurtma, 10%% chegirma) ===\n");
    printf("%-15s %-10s %10s %10s\n", "Xizmat", "Avto", "Oddiy", "1-buyurtma");
    for (s = 0; s < 4; s++)
        for (c = 0; c < 3; c++)
            printf("%-15s %-10s %10d %10d\n", names[s], cars[c],
                   calc_price(base[s], extra[c], 0, is_sub[s], 10),
                   calc_price(base[s], extra[c], 1, is_sub[s], 10));

    /* Bo'sh vaqtlar: 09:00 ... 18:00, soat 12:30 bo'lganda, kamida 60 daqiqa oldin */
    int minutes[10], booked[10] = {2, 0, 0, 1, 2, 0, 0, 0, 1, 0};
    int out[10], i, n;
    for (i = 0; i < 10; i++)
        minutes[i] = (9 + i) * 60;

    n = free_slots(booked, minutes, 10, 2, 1, 12 * 60 + 30, 60, out);
    printf("\n=== Bugun, soat 12:30, bo'sh vaqtlar (%d ta) ===\n", n);
    for (i = 0; i < n; i++)
        printf("  %02d:00\n", 9 + out[i]);
    return 0;
}
