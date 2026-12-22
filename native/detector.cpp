// Independent C++ implementation of VisionTrack's bounded synthetic RGB detector.
#include <algorithm>
#include <array>
#include <charconv>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <tuple>
#include <vector>

namespace {
constexpr int WIDTH = 128, HEIGHT = 80, PIXELS = WIDTH * HEIGHT;
constexpr int FRAME_BYTES = PIXELS * 3, MAX_FRAMES = 120;
using Frame = std::array<unsigned char, FRAME_BYTES>;
constexpr std::array<std::string_view, 3> LABELS{"blue", "green", "red"};

struct Detection {
    int label, x1, y1, x2, y2, area;
};

int bounded_int(const char* arg, int lower, int upper) {
    std::string_view text(arg);
    int val = 0;
    auto parsed = std::from_chars(text.data(), text.data() + text.size(), val);
    if (parsed.ec != std::errc{} || parsed.ptr != text.data() + text.size()
        || val < lower || val > upper) {
        throw std::runtime_error("invalid bounded integer");
    }
    return val;
}

int classify(int r, int g, int b) {
    if (r >= 150 && r >= std::max(g, b) + 75) return 2;
    if (g >= 150 && g >= std::max(r, b) + 75) return 1;
    if (b >= 150 && b >= std::max(r, g) + 75) return 0;
    return -1;
}

std::vector<Detection> detect(const Frame& frame, int min_area) {
    std::array<int, PIXELS> labels{};
    for (int i = 0; i < PIXELS; ++i) {
        labels[i] = classify(frame[3*i], frame[3*i+1], frame[3*i+2]);
    }
    std::array<int, PIXELS> queue{};
    std::vector<Detection> results;
    for (int i = 0; i < PIXELS; ++i) {
        const int label = labels[i];
        if (label < 0) continue;
        int start = 0, end = 1;
        queue[0] = i;
        labels[i] = -1;
        int x1 = i % WIDTH, x2 = x1, y1 = i / WIDTH, y2 = y1;
        while (start < end) {
            int point = queue[start++], x = point % WIDTH, y = point / WIDTH;
            x1 = std::min(x1, x); x2 = std::max(x2, x);
            y1 = std::min(y1, y); y2 = std::max(y2, y);
            auto visit = [&](int n) {
                if (labels[n] == label) {
                    labels[n] = -1;
                    queue[end++] = n;
                }
            };
            if (x > 0) visit(point-1);
            if (x+1 < WIDTH) visit(point+1);
            if (y > 0) visit(point-WIDTH);
            if (y+1 < HEIGHT) visit(point+WIDTH);
        }
        if (end >= min_area) results.push_back({label, x1, y1, x2+1, y2+1, end});
    }
    std::sort(results.begin(), results.end(), [](const Detection& a, const Detection& b) {
        return std::tie(a.label, a.x1, a.y1, a.x2, a.y2) < std::tie(b.label, b.x1, b.y1, b.x2, b.y2);
    });
    return results;
}

std::vector<Frame> load_frames() {
    std::vector<Frame> frames;
    Frame frame{};
    while (std::cin.read(reinterpret_cast<char*>(frame.data()), FRAME_BYTES)) {
        if (frames.size() == MAX_FRAMES) throw std::runtime_error("frame limit exceeded");
        frames.push_back(frame);
    }
    if (!std::cin.eof() || std::cin.bad() || std::cin.gcount() != 0 || frames.empty())
        throw std::runtime_error("expected complete nonempty packed RGB frames");
    return frames;
}

void write_report(const std::vector<std::int64_t>& samples,
                  const std::vector<std::vector<Detection>>& frames) {
    std::cout << "{\"elapsed_ns\":[";
    for (std::size_t i = 0; i < samples.size(); ++i) {
        if (i) std::cout << ',';
        std::cout << samples[i];
    }
    std::cout << "],\"frames\":[";
    for (std::size_t i = 0; i < frames.size(); ++i) {
        if (i) std::cout << ',';
        std::cout << '[';
        for (std::size_t j = 0; j < frames[i].size(); ++j) {
            const auto& d = frames[i][j];
            if (j) std::cout << ',';
            std::cout << "{\"label\":\"" << LABELS[d.label] << "\",\"box\":["
                      << d.x1 << ',' << d.y1 << ',' << d.x2 << ',' << d.y2
                      << "],\"area\":" << d.area << '}';
        }
        std::cout << ']';
    }
    std::cout << "]}\n";
}
}  // namespace

int main(int argc, char** argv) {
    try {
        if (argc != 3) throw std::runtime_error("usage: detector MIN_AREA REPEATS < packed.rgb");
        int min_area = bounded_int(argv[1], 1, PIXELS);
        int repeats = bounded_int(argv[2], 1, 10);
        auto frames = load_frames();
        std::vector<std::int64_t> timings;
        std::vector<std::vector<Detection>> result;
        for (int repeat = 0; repeat < repeats; ++repeat) {
            result.clear();
            result.reserve(frames.size());
            auto start = std::chrono::steady_clock::now();
            for (const auto& frame : frames) result.push_back(detect(frame, min_area));
            auto elapsed = std::chrono::steady_clock::now() - start;
            timings.push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(elapsed).count());
        }
        write_report(timings, result);
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 2;
    }
}
