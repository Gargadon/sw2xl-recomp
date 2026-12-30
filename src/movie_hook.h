// The movies are WMV9 at 1280x720. The game decodes them with a library made for
// the vector unit of the console, which is slow once recompiled. These hooks give
// the compressed pictures to FFmpeg instead. The sound and the timing of the
// player do not change.
//
// The base game and the XL module hold the same library at different addresses,
// so each one includes this file and defines its own hooks. If FFmpeg cannot open
// a movie, the library of the game decodes it.
//
// SW2_MOVIE_DECODER=guest always uses the library of the game. With "compare"
// both decode each picture, and the log shows the differences and the times.
#pragma once

#include <rex/logging/log_category.h>
#include <rex/ppc/hook.h>
#include <rex/ppc/recompiled_code.h>

#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <mutex>
#include <string_view>
#include <unordered_map>
#include <vector>

#include "movie_decoder.h"

// Each module links its own FFmpeg, so nothing here may be shared between them.
namespace {
namespace sw2_movie {

enum class Mode { kNative, kGuest, kCompare };

inline Mode SelectedMode() {
  static const Mode mode = [] {
    const char* value = std::getenv("SW2_MOVIE_DECODER");
    const std::string_view name = value ? value : "";
    if (name == "guest") return Mode::kGuest;
    if (name == "compare") return Mode::kCompare;
    return Mode::kNative;
  }();
  return mode;
}

inline uint8_t* Host(uint8_t* base, uint32_t address) {
#if REX_PHYSICAL_OFFSET_IN_CODE
  if (address >= 0xE0000000u) address += 0x1000;
#endif
  return base + address;
}

inline uint32_t Load32(uint8_t* base, uint32_t address) {
  uint32_t value;
  std::memcpy(&value, Host(base, address), sizeof(value));
  return __builtin_bswap32(value);
}

inline uint32_t Load16(uint8_t* base, uint32_t address) {
  uint16_t value;
  std::memcpy(&value, Host(base, address), sizeof(value));
  return __builtin_bswap16(value);
}

inline void Store32(uint8_t* base, uint32_t address, uint32_t value) {
  value = __builtin_bswap32(value);
  std::memcpy(Host(base, address), &value, sizeof(value));
}

// Fields of the object that the player keeps for each video stream.
constexpr uint32_t kStream = 32;         // In the interface: address of the object.
constexpr uint32_t kWidth = 32;
constexpr uint32_t kHeight = 36;
constexpr uint32_t kFormat = 44;
constexpr uint32_t kCodec = 68;
constexpr uint32_t kHeaderPending = 80;  // The next read returns the sequence header.
constexpr uint32_t kHeader = 84;
constexpr uint32_t kHeaderSize = 88;
constexpr uint32_t kPictureSize = 108;
constexpr uint32_t kReader = 3308;       // In the codec: function that reads the data.
constexpr uint32_t kWmv3 = 0x574D5633;

using Clock = std::chrono::steady_clock;

inline double Milliseconds(Clock::time_point start) {
  return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

struct Movie {
  Sw2MovieDecoder* decoder = nullptr;
  bool has_picture = false;
  std::vector<uint8_t> packet;
  std::mutex mutex;

  // Only for the comparison.
  std::vector<uint8_t> picture;
  uint32_t decoded = 0, compared = 0, different = 0, missing = 0;
  int largest_difference = 0;
  double guest_time = 0, native_time = 0, guest_worst = 0, native_worst = 0;

  ~Movie() { sw2_movie_close(decoder); }
};

inline std::mutex& MoviesMutex() {
  static std::mutex mutex;
  return mutex;
}

inline std::unordered_map<uint32_t, std::shared_ptr<Movie>>& Movies() {
  static std::unordered_map<uint32_t, std::shared_ptr<Movie>> movies;
  return movies;
}

inline std::shared_ptr<Movie> FindMovie(uint32_t stream) {
  std::lock_guard lock(MoviesMutex());
  const auto found = Movies().find(stream);
  return found == Movies().end() ? nullptr : found->second;
}

// Returns the state of a movie, creating it at its first picture. Its decoder is
// null when the library of the game must decode it.
inline std::shared_ptr<Movie> OpenMovie(uint8_t* base, uint32_t stream) {
  std::lock_guard lock(MoviesMutex());
  auto& movie = Movies()[stream];
  if (movie) return movie;
  movie = std::make_shared<Movie>();
  const uint32_t width = Load32(base, stream + kWidth);
  const uint32_t height = Load32(base, stream + kHeight);
  const uint32_t header = Load32(base, stream + kHeader);
  const uint32_t header_size = Load16(base, stream + kHeaderSize);
  const bool supported = Load32(base, stream + kFormat) == kWmv3 && header && width && height &&
                         width <= 1920 && height <= 1088 && !(width & 1) && !(height & 1) &&
                         Load32(base, stream + kPictureSize) == width * height * 3 / 2;
  if (supported) {
    movie->decoder = sw2_movie_open(Host(base, header), header_size, static_cast<int>(width),
                                    static_cast<int>(height));
  }
  if (!movie->decoder) {
    REXLOG_WARN("Movie decoder: {}x{} format {:08X} is left to the game", width, height,
                Load32(base, stream + kFormat));
  }
  return movie;
}

inline void ReportComparison(const Movie& movie) {
  REXLOG_WARN(
      "Movie decoder: {} pictures, {} compared, {} different (largest {}), {} missing. The game: "
      "{:.2f} ms, {:.2f} at most. FFmpeg: {:.2f} ms, {:.2f} at most",
      movie.decoded, movie.compared, movie.different, movie.largest_difference, movie.missing,
      movie.guest_time / movie.decoded, movie.guest_worst, movie.native_time / movie.decoded,
      movie.native_worst);
}

inline void CloseMovie(uint32_t stream) {
  std::shared_ptr<Movie> movie;
  {
    std::lock_guard lock(MoviesMutex());
    const auto found = Movies().find(stream);
    if (found == Movies().end()) return;
    movie = std::move(found->second);
    Movies().erase(found);
  }
  if (SelectedMode() == Mode::kCompare && movie->decoded) ReportComparison(*movie);
}

// Reads one whole compressed picture, in as many parts as the player gives.
inline void ReadPacket(PPCContext& ctx, uint8_t* base, uint32_t reader, std::vector<uint8_t>& out) {
  const uint32_t stack = ctx.r1.u32;
  const uint32_t frame = stack - 128;
  const uint32_t more = frame + 80, size = frame + 84, data = frame + 88;
  Store32(base, frame, stack);
  ctx.r1.u32 = frame;
  out.clear();
  for (;;) {
    Store32(base, more, 1);
    Store32(base, size, 0);
    Store32(base, data, 0);
    ctx.r3.u64 = reader;
    ctx.r4.u64 = 0;
    ctx.r5.u64 = data;
    ctx.r6.u64 = 4;
    ctx.r7.u64 = size;
    ctx.r8.u64 = more;
    SW2_READ_MOVIE(ctx, base);
    const uint32_t part = Load32(base, size);
    const uint32_t from = Load32(base, data);
    if (!part || !from) break;
    out.insert(out.end(), Host(base, from), Host(base, from) + part);
    if (!Load32(base, more)) break;
  }
  ctx.r1.u32 = stack;
}

// Decodes the next picture. *r4 receives the size of the picture to show, or 0.
inline void Decode(PPCContext& ctx, uint8_t* base, PPCFunc* guest) {
  const uint32_t stream = Load32(base, ctx.r3.u32 + kStream);
  const Mode mode = SelectedMode();
  const auto movie = mode == Mode::kGuest ? nullptr : OpenMovie(base, stream);
  if (!movie || !movie->decoder) return guest(ctx, base);
  std::lock_guard lock(movie->mutex);

  if (mode == Mode::kCompare) {
    const uint32_t result = ctx.r4.u32;
    movie->packet.clear();
    auto start = Clock::now();
    guest(ctx, base);
    double time = Milliseconds(start);
    movie->guest_time += time;
    movie->guest_worst = std::max(movie->guest_worst, time);
    if (movie->packet.size() < 2) return;
    start = Clock::now();
    const int status =
        sw2_movie_decode(movie->decoder, movie->packet.data(), movie->packet.size());
    time = Milliseconds(start);
    movie->native_time += time;
    movie->native_worst = std::max(movie->native_worst, time);
    movie->has_picture |= status > 0;
    if (movie->decoded < 4 || status < 0) {
      REXLOG_WARN("Movie decoder: picture {} of {} bytes: game {:08X} {} bytes, FFmpeg {}",
                  movie->decoded, movie->packet.size(), ctx.r3.u32, Load32(base, result), status);
    }
    if (++movie->decoded % 300 == 0) ReportComparison(*movie);
    return;
  }

  const uint32_t result = ctx.r4.u32;
  const uint32_t codec = Load32(base, stream + kCodec);
  ReadPacket(ctx, base, Load32(base, codec + kReader), movie->packet);
  // An empty picture means that the previous one stays on screen.
  if (movie->packet.size() > 1) {
    const int status =
        sw2_movie_decode(movie->decoder, movie->packet.data(), movie->packet.size());
    if (status > 0) movie->has_picture = true;
    if (status < 0) REXLOG_WARN("Movie decoder: a damaged picture was skipped");
  }
  const bool show = movie->packet.size() > 1 && movie->has_picture;
  Store32(base, result, show ? Load32(base, stream + kPictureSize) : 0);
  ctx.r3.u64 = 0;
}

inline void Compare(uint8_t* base, uint32_t stream, uint32_t to, Movie& movie) {
  const uint32_t width = Load32(base, stream + kWidth), height = Load32(base, stream + kHeight);
  const size_t luma = size_t{width} * height;
  movie.picture.resize(luma * 3 / 2);
  if (!sw2_movie_copy(movie.decoder, movie.picture.data(), width, movie.picture.data() + luma,
                      movie.picture.data() + luma * 5 / 4, width / 2)) {
    ++movie.missing;
    return;
  }
  const uint8_t* shown = Host(base, to);
  ++movie.compared;
  if (!std::memcmp(shown, movie.picture.data(), movie.picture.size())) return;
  size_t count = 0;
  int largest = 0;
  for (size_t i = 0; i < movie.picture.size(); ++i) {
    const int difference = std::abs(shown[i] - movie.picture[i]);
    count += difference != 0;
    largest = std::max(largest, difference);
  }
  if (++movie.different <= 4) {
    REXLOG_WARN("Movie decoder: shown picture {} differs in {} bytes, by {} at most",
                movie.compared - 1, count, largest);
  }
  movie.largest_difference = std::max(movie.largest_difference, largest);
}

// Copies the picture to the buffer r4 of r5 bytes. *r6 receives its size.
inline void GetPicture(PPCContext& ctx, uint8_t* base, PPCFunc* guest) {
  const uint32_t stream = Load32(base, ctx.r3.u32 + kStream);
  const auto movie = FindMovie(stream);
  const uint32_t size = Load32(base, stream + kPictureSize);
  const uint32_t to = ctx.r4.u32, status = ctx.r7.u32, written = ctx.r6.u32, done = ctx.r9.u32;
  if (!movie || !movie->decoder || size > ctx.r5.u32) return guest(ctx, base);
  std::lock_guard lock(movie->mutex);

  if (SelectedMode() == Mode::kCompare) {
    guest(ctx, base);
    if (!ctx.r3.u32 && Load32(base, written) == size) Compare(base, stream, to, *movie);
    return;
  }

  const uint32_t width = Load32(base, stream + kWidth), height = Load32(base, stream + kHeight);
  uint8_t* y = Host(base, to);
  uint8_t* u = y + size_t{width} * height;
  uint8_t* v = u + size_t{width / 2} * (height / 2);
  const bool copied = sw2_movie_copy(movie->decoder, y, width, u, v, width / 2);
  Store32(base, written, copied ? size : 0);
  Store32(base, status, 0);
  if (done) Store32(base, done, 1);
  ctx.r3.u64 = 0;
}

// The player jumps to another position of the movie.
inline void Flush(PPCContext& ctx, uint8_t* base, PPCFunc* guest) {
  const auto movie = FindMovie(Load32(base, ctx.r3.u32 + kStream));
  if (movie && movie->decoder) {
    std::lock_guard lock(movie->mutex);
    sw2_movie_flush(movie->decoder);
    movie->has_picture = false;
  }
  guest(ctx, base);
}

inline void Destroy(PPCContext& ctx, uint8_t* base, PPCFunc* guest) {
  CloseMovie(Load32(base, ctx.r3.u32 + kStream));
  guest(ctx, base);
}

// The player gives a part of a compressed picture to the codec. The comparison
// keeps a copy of what the library of the game reads.
inline void Read(PPCContext& ctx, uint8_t* base, PPCFunc* guest) {
  if (SelectedMode() != Mode::kCompare) return guest(ctx, base);
  const uint32_t stream = Load32(base, ctx.r3.u32 + kStream);
  const uint32_t data = ctx.r5.u32, size = ctx.r7.u32;
  const auto movie = stream ? FindMovie(stream) : nullptr;
  const bool header = stream && Load32(base, stream + kHeaderPending);
  guest(ctx, base);
  if (!movie || header || !data || !size) return;
  const uint32_t from = Load32(base, data), part = Load32(base, size);
  if (from && part) {
    movie->packet.insert(movie->packet.end(), Host(base, from), Host(base, from) + part);
  }
}

}  // namespace sw2_movie
}  // namespace
