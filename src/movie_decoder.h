// Decodes the WMV9 pictures of the movies with FFmpeg.
#pragma once

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct Sw2MovieDecoder Sw2MovieDecoder;

// extradata is the sequence header stored in the movie. Returns null on failure.
Sw2MovieDecoder* sw2_movie_open(const uint8_t* extradata, size_t extradata_size, int width,
                                int height);
void sw2_movie_close(Sw2MovieDecoder* decoder);
// Forgets the pictures decoded so far, before a jump to another position.
void sw2_movie_flush(Sw2MovieDecoder* decoder);
// Decodes one compressed picture. Returns 1 when there is a new picture to show,
// 0 when there is none yet, and -1 on failure.
int sw2_movie_decode(Sw2MovieDecoder* decoder, const uint8_t* data, size_t size);
// Copies the picture to show as planar 4:2:0. Returns 0 when there is none.
int sw2_movie_copy(const Sw2MovieDecoder* decoder, uint8_t* y, size_t y_stride, uint8_t* u,
                   uint8_t* v, size_t uv_stride);

#ifdef __cplusplus
}
#endif
