#include <rex/filesystem/file_system_factory.h>
#include <rex/filesystem/stfs.h>
#include <rex/init.h>

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <span>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace fs = std::filesystem;

// Runs only the filesystem module of the SDK, which parses the packages.
class FileSystemSession {
 public:
  FileSystemSession() {
    rex::Config config;
    config.core_modules = {"rexfilesystem"};
    if (auto started = rex::Init(config); !started)
      throw std::runtime_error("Cannot start the ReXGlue filesystem: " +
                               started.error().GetDescription());
  }
  ~FileSystemSession() { rex::Shutdown(); }
  FileSystemSession(const FileSystemSession&) = delete;
  FileSystemSession& operator=(const FileSystemSession&) = delete;
};

bool Extract(const fs::path& package, const fs::path& destination,
             std::string_view name = "SW2XL_US.dll") {
  auto* files = REX_FILES();
  if (!files) throw std::runtime_error("The ReXGlue filesystem module is not running.");
  if (!files->ReadPackageHeader(package)) return false;
  const auto container = files->OpenContainer(package);
  if (!container) return false;
  const auto nodes = (*container)->GetNodes();
  const auto node = std::ranges::find_if(
      nodes, [&](const auto& candidate) { return candidate.info.name == name; });
  if (node == nodes.end()) return false;
  std::vector<uint8_t> bytes(node->info.size);
  size_t count = 0;
  while (count < bytes.size()) {
    const auto read = (*container)->Read(*node, count, std::span(bytes).subspan(count));
    if (!read || *read == 0) break;
    count += *read;
  }
  if (count != bytes.size() ||
      bytes.size() < 4 || bytes[0] != 'X' || bytes[1] != 'E' ||
      bytes[2] != 'X' || bytes[3] != '2')
    throw std::runtime_error("Invalid or incomplete " + std::string(name) + " in " + package.string());
  fs::create_directories(destination.parent_path());
  auto temporary = destination;
  temporary += ".tmp";
  {
    std::ofstream output(temporary, std::ios::binary | std::ios::trunc);
    output.write(reinterpret_cast<const char*>(bytes.data()), bytes.size());
    output.close();
    if (!output) throw std::runtime_error("Cannot write " + temporary.string());
  }
  fs::rename(temporary, destination);
  std::cout << "Extracted " << name << " from " << package << '\n';
  return true;
}

int main(int argc, char** argv) {
  try {
    const FileSystemSession session;
    if (argc == 5 && std::string_view(argv[1]) == "--tu") {
      const fs::path package(argv[2]), base(argv[3]), directory(argv[4]);
      const auto executable = directory / "default.xex";
      const auto patch = directory / "default.xexp";
      if (!fs::is_regular_file(base))
        throw std::runtime_error("Base executable not found: " + base.string());
      if (!fs::is_regular_file(patch) && !Extract(package, patch, "default.xexp"))
        throw std::runtime_error("Title Update #3 patch not found in " + package.string() +
                                 ". Set SW2_TU_PACKAGE to the original TU #3 container.");
      // ReXGlue applies the sibling XEXP in memory. Keep an unpatched copy.
      if (!fs::is_regular_file(executable)) {
        fs::create_directories(directory);
        fs::copy_file(base, executable);
      }
      return 0;
    }
    if (argc != 3) throw std::runtime_error("Usage: sw2_prepare_xl <DLC root> <destination>");
    const fs::path root(argv[1]), destination(argv[2]);
    if (fs::is_regular_file(destination)) return 0;
    if (fs::is_directory(root)) {
      for (const auto& item : fs::recursive_directory_iterator(root)) {
        if (item.is_regular_file() && Extract(item.path(), destination)) return 0;
      }
    } else if (fs::is_regular_file(root) && Extract(root, destination)) {
      return 0;
    }
    throw std::runtime_error("SW2XL_US.dll not found in DLC packages at " + root.string() +
                             ". Set SW2_DLC_ROOT to your extracted XL package directory.");
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
  }
}
