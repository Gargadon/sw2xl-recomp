// sw2xl-recomp - Samurai Warriors 2: Xtreme Legends for ReXGlue
//
// Customize the app by overriding the hooks of rex::app::TitleApp.
// Include the generated init header first: it declares GetRecompiledModule().

#pragma once

#include <rex/app/title_app.h>
#include <rex/setting.h>
#include <rex/settings_registry.h>
#include <rex/ui/ui_system.h>

#include "dlc_installer.h"

class Sw2Settings : public rex::SettingOwner {
 public:
  Sw2Settings() : SettingOwner("sw2") {}

  REX_SETTING(std::filesystem::path, dlc_root, "",
              "Install the STFS DLC packages below this folder before the game starts",
              rex::kNoSave);
};

class SamuraiWarriors2App : public rex::app::TitleApp {
 public:
  SamuraiWarriors2App() : TitleApp("samurai_warriors_2", GetRecompiledModule()) {}

 protected:
  rex::Result<void> OnConfigure(rex::SettingsRegistry& settings) override {
    // The base game stays the data root; the updated executable is the entry.
    REX_TRY_VOID(settings.SetText(rex::SettingLayer::kTitle, "title.entry",
                                  "Samurai Warriors 2 Title Update #3\\default.xex"));
    return settings.Register(settings_);
  }

  rex::Result<void> OnTitleLaunch(rex::kernel::TitleRuntime& title) override {
    const std::filesystem::path root = settings_.dlc_root.Get();
    if (!root.empty()) {
      const auto report = sw2_install_dlc(title, root);
      GetUI().ShowMessage(report.success ? rex::MessageType::kInfo : rex::MessageType::kError,
                          "DLC", report.message);
    }
    return rex::Ok();
  }

 private:
  Sw2Settings settings_;
};
