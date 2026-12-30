// FFmpeg configuration for the movie decoder of this project. It takes the
// platform settings of the SDK's copy and enables only WMV9 (WMV3), in plain C:
// the SDK builds FFmpeg without an assembler.
#pragma once

#include_next "config.h"

#undef ARCH_X86
#undef ARCH_X86_32
#undef ARCH_X86_64
#undef ARCH_AARCH64
#undef ARCH_ARM
#undef HAVE_INLINE_ASM
#undef HAVE_MMX_INLINE
#undef HAVE_MMXEXT_INLINE
#undef HAVE_SSE_INLINE
#undef HAVE_SSE2_INLINE
#undef HAVE_NEON
#undef HAVE_ARMV8
#define ARCH_X86 0
#define ARCH_X86_32 0
#define ARCH_X86_64 0
#define ARCH_AARCH64 0
#define ARCH_ARM 0
#define HAVE_INLINE_ASM 0
#define HAVE_MMX_INLINE 0
#define HAVE_MMXEXT_INLINE 0
#define HAVE_SSE_INLINE 0
#define HAVE_SSE2_INLINE 0
#define HAVE_NEON 0
#define HAVE_ARMV8 0

#undef CONFIG_WMV3_DECODER
#undef CONFIG_VC1_DECODER
#undef CONFIG_BLOCKDSP
#undef CONFIG_ERROR_RESILIENCE
#undef CONFIG_H264CHROMA
#undef CONFIG_HPELDSP
#undef CONFIG_IDCTDSP
#undef CONFIG_INTRAX8
#undef CONFIG_ME_CMP
#undef CONFIG_MPEG_ER
#undef CONFIG_MPEGVIDEO
#undef CONFIG_QPELDSP
#undef CONFIG_STARTCODE
#undef CONFIG_VC1DSP
#undef CONFIG_VIDEODSP
#define CONFIG_WMV3_DECODER 1
#define CONFIG_VC1_DECODER 1
#define CONFIG_BLOCKDSP 1
#define CONFIG_ERROR_RESILIENCE 1
#define CONFIG_H264CHROMA 1
#define CONFIG_HPELDSP 1
#define CONFIG_IDCTDSP 1
#define CONFIG_INTRAX8 1
#define CONFIG_ME_CMP 1
#define CONFIG_MPEG_ER 1
#define CONFIG_MPEGVIDEO 1
#define CONFIG_QPELDSP 1
#define CONFIG_STARTCODE 1
#define CONFIG_VC1DSP 1
#define CONFIG_VIDEODSP 1

// Used only by the WMA audio decoders, which are not built here.
#undef CONFIG_DCT
#undef CONFIG_MDCT
#undef CONFIG_RDFT
#undef CONFIG_FFT
#define CONFIG_DCT 0
#define CONFIG_MDCT 0
#define CONFIG_RDFT 0
#define CONFIG_FFT 0
