#include "movie_decoder.h"

#include <stdlib.h>
#include <string.h>

#include "libavcodec/avcodec.h"

struct Sw2MovieDecoder {
  AVCodecContext* context;
  AVPacket* packet;
  AVFrame* decoded;
  AVFrame* shown;
  int width;
  int height;
};

Sw2MovieDecoder* sw2_movie_open(const uint8_t* extradata, size_t extradata_size, int width,
                                int height) {
  const AVCodec* codec = avcodec_find_decoder(AV_CODEC_ID_WMV3);
  Sw2MovieDecoder* decoder = calloc(1, sizeof(*decoder));
  if (!codec || !decoder || extradata_size < 4 || width <= 0 || height <= 0) goto failed;
  decoder->width = width;
  decoder->height = height;
  decoder->context = avcodec_alloc_context3(codec);
  decoder->packet = av_packet_alloc();
  decoder->decoded = av_frame_alloc();
  decoder->shown = av_frame_alloc();
  if (!decoder->context || !decoder->packet || !decoder->decoded || !decoder->shown) goto failed;
  decoder->context->extradata = av_mallocz(extradata_size + AV_INPUT_BUFFER_PADDING_SIZE);
  if (!decoder->context->extradata) goto failed;
  memcpy(decoder->context->extradata, extradata, extradata_size);
  decoder->context->extradata_size = (int)extradata_size;
  decoder->context->width = decoder->context->coded_width = width;
  decoder->context->height = decoder->context->coded_height = height;
  decoder->context->thread_count = 1;
  if (avcodec_open2(decoder->context, codec, NULL) < 0) goto failed;
  return decoder;
failed:
  sw2_movie_close(decoder);
  return NULL;
}

void sw2_movie_close(Sw2MovieDecoder* decoder) {
  if (!decoder) return;
  avcodec_free_context(&decoder->context);
  av_packet_free(&decoder->packet);
  av_frame_free(&decoder->decoded);
  av_frame_free(&decoder->shown);
  free(decoder);
}

void sw2_movie_flush(Sw2MovieDecoder* decoder) {
  avcodec_flush_buffers(decoder->context);
  av_frame_unref(decoder->shown);
}

// When a movie has B pictures, FFmpeg holds the first one until it gets the next.
// The console shows it at once, so a second decoder that ends there returns it.
static int decode_alone(Sw2MovieDecoder* decoder, const uint8_t* data, size_t size) {
  const AVCodecContext* context = decoder->context;
  Sw2MovieDecoder* alone = sw2_movie_open(context->extradata, context->extradata_size,
                                          decoder->width, decoder->height);
  if (!alone) return 0;
  int shown = 0;
  if (av_new_packet(alone->packet, (int)size) >= 0) {
    memcpy(alone->packet->data, data, size);
    if (avcodec_send_packet(alone->context, alone->packet) >= 0 &&
        avcodec_send_packet(alone->context, NULL) >= 0 &&
        avcodec_receive_frame(alone->context, alone->decoded) >= 0 &&
        alone->decoded->format == AV_PIX_FMT_YUV420P && alone->decoded->width == decoder->width &&
        alone->decoded->height == decoder->height) {
      av_frame_move_ref(decoder->shown, alone->decoded);
      shown = 1;
    }
  }
  sw2_movie_close(alone);
  return shown;
}

int sw2_movie_decode(Sw2MovieDecoder* decoder, const uint8_t* data, size_t size) {
  // FFmpeg 4.4 rejects a picture whose last block takes the only bit left, so
  // one empty byte follows the data. A picture of 0 or 1 bytes repeats the last.
  const size_t spare = size > 1 ? 1 : 0;
  if (av_new_packet(decoder->packet, (int)(size + spare)) < 0) return -1;
  memcpy(decoder->packet->data, data, size);
  memset(decoder->packet->data + size, 0, spare);
  int result = avcodec_send_packet(decoder->context, decoder->packet);
  av_packet_unref(decoder->packet);
  if (result < 0) return -1;
  int shown = 0;
  while ((result = avcodec_receive_frame(decoder->context, decoder->decoded)) >= 0) {
    const AVFrame* frame = decoder->decoded;
    if (frame->format != AV_PIX_FMT_YUV420P || frame->width != decoder->width ||
        frame->height != decoder->height) {
      return -1;
    }
    av_frame_unref(decoder->shown);
    av_frame_move_ref(decoder->shown, decoder->decoded);
    shown = 1;
  }
  if (result != AVERROR(EAGAIN)) return -1;
  if (!shown && !decoder->shown->data[0]) shown = decode_alone(decoder, data, size);
  return shown;
}

static void copy_plane(uint8_t* to, size_t to_stride, const uint8_t* from, int from_stride,
                       int width, int height) {
  for (int row = 0; row < height; ++row) {
    memcpy(to + row * to_stride, from + (ptrdiff_t)row * from_stride, width);
  }
}

int sw2_movie_copy(const Sw2MovieDecoder* decoder, uint8_t* y, size_t y_stride, uint8_t* u,
                   uint8_t* v, size_t uv_stride) {
  const AVFrame* frame = decoder->shown;
  if (!frame->data[0]) return 0;
  copy_plane(y, y_stride, frame->data[0], frame->linesize[0], decoder->width, decoder->height);
  copy_plane(u, uv_stride, frame->data[1], frame->linesize[1], decoder->width / 2,
             decoder->height / 2);
  copy_plane(v, uv_stride, frame->data[2], frame->linesize[2], decoder->width / 2,
             decoder->height / 2);
  return 1;
}
