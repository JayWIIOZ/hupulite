import { defaultWindowIcon } from "@tauri-apps/api/app";
import { invoke, isTauri } from "@tauri-apps/api/core";
import { Menu, MenuItem } from "@tauri-apps/api/menu";
import { TrayIcon } from "@tauri-apps/api/tray";
import { getCurrentWindow } from "@tauri-apps/api/window";

async function showMainWindow() {
  const win = getCurrentWindow();
  await win.show();
  await win.setFocus();
}

/** 关闭窗口时隐藏到托盘；托盘菜单显示 / 退出。 */
export async function setupTauriShell(): Promise<void> {
  if (!isTauri()) return;

  const win = getCurrentWindow();
  await win.onCloseRequested(async (event) => {
    event.preventDefault();
    await win.hide();
  });

  const showItem = await MenuItem.new({
    id: "show",
    text: "显示主窗口",
    action: () => {
      void showMainWindow();
    },
  });
  const quitItem = await MenuItem.new({
    id: "quit",
    text: "退出 HupuLite",
    action: () => {
      void invoke("quit");
    },
  });
  const menu = await Menu.new({
    items: [showItem, quitItem],
  });

  const icon = (await defaultWindowIcon()) ?? undefined;
  await TrayIcon.new({
    icon,
    tooltip: "HupuLite",
    menu,
    showMenuOnLeftClick: true,
    action: (e) => {
      if (e.type === "DoubleClick") {
        void showMainWindow();
      }
    },
  });
}
