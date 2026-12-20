"""
主题样式模块

职责:
- 定义 macOS 桌面风格的 CSS 变量和三套主题样式（浅色 / 深色 / 粉色）
- 提供主题初始化和切换功能，同步 Quasar 主色与自定义变量
"""

from nicegui import ui


# 三套主题的统一主色，CSS 变量 --text-accent 与 Quasar primary 共用同一色值，
# 避免按钮/开关/进度条与强调文字出现色相错配。
LIGHT_PRIMARY = "#007aff"
DARK_PRIMARY = "#0a84ff"
PINK_PRIMARY = "#e5628e"


# 主题 CSS 样式
THEME_CSS = '''
<style>
    :root {
        /* 字体栈：桌面端离线运行，不加载外网 Web 字体，
           按平台依次回退到各自的系统 UI 字体（含中文字形） */
        --font-sans: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display",
                     "PingFang SC", "Hiragino Sans GB", "Segoe UI", "Microsoft YaHei",
                     "Helvetica Neue", Arial, sans-serif;
        --font-mono: "SFMono-Regular", ui-monospace, Menlo, Consolas, "Liberation Mono",
                     "Courier New", monospace;

        /* 浅色主题（macOS 清透中性色阶） */
        --bg-sidebar: #f0f1f4;
        --bg-panel: #f7f8fa;
        --bg-content: #ffffff;
        --bg-card: #ffffff;
        --bg-hover: #eaecf0;
        --bg-selected: rgba(0, 122, 255, 0.11);
        --bg-selected-inactive: #e4e7ec;
        --bg-control: rgba(15, 23, 42, 0.045);
        --bg-control-hover: rgba(15, 23, 42, 0.075);
        --bg-segment: rgba(15, 23, 42, 0.055);
        --glass-bg: rgba(255, 255, 255, 0.84);
        --glass-border: rgba(15, 23, 42, 0.09);
        --focus-ring: rgba(0, 122, 255, 0.22);
        --border-color: rgba(15, 23, 42, 0.08);
        --border-strong: rgba(15, 23, 42, 0.14);
        --text-primary: #1d1d1f;
        --text-secondary: #4e5560;
        /* 次级小字在各浅色面板上仍需满足 WCAG AA 4.5:1。 */
        --text-muted: #666e7a;
        --text-accent: #007aff;
        --code-bg: rgba(15, 23, 42, 0.055);
        --code-text: #c2395b;
        --pre-bg: #f6f7f9;
        --pre-text: #1d1d1f;
        --shadow-card: 0 1px 2px rgba(15, 23, 42, 0.05), 0 0 0 0.5px rgba(15, 23, 42, 0.05);
        --shadow-btn: 0 1px 1.5px rgba(15, 23, 42, 0.04), 0 0 0 0.5px rgba(15, 23, 42, 0.08);
        --shadow-segment: 0 1px 2.5px rgba(15, 23, 42, 0.09), 0 0 0 0.5px rgba(15, 23, 42, 0.04);
        --shadow-popover: 0 0 0 0.5px rgba(15, 23, 42, 0.09),
                          0 12px 32px rgba(15, 23, 42, 0.12),
                          0 2px 6px rgba(15, 23, 42, 0.05);
        --shadow-dialog: 0 0 0 0.5px rgba(15, 23, 42, 0.10),
                         0 22px 60px rgba(15, 23, 42, 0.20),
                         0 4px 14px rgba(15, 23, 42, 0.07);
        --shadow-paper: 0 4px 18px rgba(15, 23, 42, 0.09), 0 0 0 0.5px rgba(15, 23, 42, 0.07);
        --scrollbar-thumb: rgba(15, 23, 42, 0.18);
        --scrollbar-thumb-hover: rgba(15, 23, 42, 0.34);
        --text-danger: #d92d20;
        --status-ready: #22a06b;
        --toolbar-height: 44px;
        --radius-sm: 6px;
        --radius-md: 8px;
        --radius-lg: 12px;
        --control-radius: 7px;
        --control-height: 30px;
        --ease-mac: cubic-bezier(0.2, 0, 0, 1);
    }

    body.body--dark {
        /* 深色主题 - Apple 石墨黑层次 */
        --bg-sidebar: #1c1c1e;
        --bg-panel: #222225;
        --bg-content: #161618;
        --bg-card: #242427;
        --bg-hover: #2e2e33;
        --bg-selected: rgba(10, 132, 255, 0.22);
        --bg-selected-inactive: #323238;
        --bg-control: rgba(255, 255, 255, 0.065);
        --bg-control-hover: rgba(255, 255, 255, 0.10);
        --bg-segment: rgba(255, 255, 255, 0.075);
        --glass-bg: rgba(34, 34, 38, 0.84);
        --glass-border: rgba(255, 255, 255, 0.12);
        --focus-ring: rgba(10, 132, 255, 0.30);
        --border-color: rgba(255, 255, 255, 0.085);
        --border-strong: rgba(255, 255, 255, 0.15);
        --text-primary: #f2f2f7;
        --text-secondary: #c7c7cc;
        --text-muted: #98989f;
        --text-accent: #0a84ff;
        --code-bg: rgba(255, 255, 255, 0.08);
        --code-text: #ff7b9c;
        --pre-bg: #1f1f23;
        --pre-text: #f2f2f7;
        --shadow-card: 0 1px 2px rgba(0, 0, 0, 0.40), inset 0 1px 0 rgba(255, 255, 255, 0.04);
        --shadow-btn: 0 1px 2px rgba(0, 0, 0, 0.35), inset 0 0.5px 0 rgba(255, 255, 255, 0.08);
        --shadow-segment: 0 1px 3px rgba(0, 0, 0, 0.45), inset 0 0.5px 0 rgba(255, 255, 255, 0.08);
        --shadow-popover: 0 0 0 0.5px rgba(255, 255, 255, 0.14),
                          0 16px 40px rgba(0, 0, 0, 0.55),
                          0 2px 8px rgba(0, 0, 0, 0.35);
        --shadow-dialog: 0 0 0 0.5px rgba(255, 255, 255, 0.15),
                         0 26px 70px rgba(0, 0, 0, 0.65);
        --shadow-paper: 0 6px 24px rgba(0, 0, 0, 0.45), 0 0 0 0.5px rgba(255, 255, 255, 0.08);
        --scrollbar-thumb: rgba(255, 255, 255, 0.20);
        --scrollbar-thumb-hover: rgba(255, 255, 255, 0.38);
        --text-danger: #ff6961;
        --status-ready: #30d158;
    }

    body.theme-pink {
        /* 少女粉主题 - 仅替换强调色（--text-accent 与 PINK_PRIMARY 保持一致） */
        --bg-selected: rgba(229, 98, 142, 0.13);
        --text-accent: #e5628e;
        --focus-ring: rgba(229, 98, 142, 0.34);
    }

    *, *::before, *::after {
        box-sizing: border-box;
    }

    body {
        font-family: var(--font-sans);
        color: var(--text-primary);
        -webkit-font-smoothing: antialiased;
        -moz-osx-font-smoothing: grayscale;
        text-rendering: optimizeLegibility;
    }

    /* 全局去 Material 化：禁用水波纹、切换为轻盈细线条图标 */
    .q-ripple { display: none !important; }
    .q-icon.material-icons {
        font-family: "Material Icons Outlined", "Material Icons" !important;
    }

    /* Mac 风格细窄悬浮滚动条（原生滚动与 Quasar ScrollArea 同步美化） */
    *::-webkit-scrollbar { width: 6px; height: 6px; }
    *::-webkit-scrollbar-track { background: transparent; }
    *::-webkit-scrollbar-thumb {
        background: transparent;
        border-radius: 999px;
        transition: background-color 180ms var(--ease-mac);
    }
    *:hover::-webkit-scrollbar-thumb { background: var(--scrollbar-thumb); }
    *::-webkit-scrollbar-thumb:hover { background: var(--scrollbar-thumb-hover); }
    .q-scrollarea__thumb {
        background: var(--scrollbar-thumb) !important;
        border-radius: 999px !important;
        width: 5px !important;
        right: 2px !important;
        opacity: 0 !important;
        transition: opacity 200ms var(--ease-mac), background-color 150ms var(--ease-mac) !important;
    }
    .q-scrollarea:hover .q-scrollarea__thumb,
    .q-scrollarea__thumb:hover,
    .q-scrollarea__thumb:active {
        opacity: 0.9 !important;
    }
    .q-scrollarea__thumb:hover { background: var(--scrollbar-thumb-hover) !important; }
    .q-scrollarea__bar { background: transparent !important; width: 7px !important; }

    /* 统一过渡与按钮按压反馈 */
    .q-btn {
        border-radius: var(--control-radius);
        transition: background-color 140ms var(--ease-mac),
                    color 140ms var(--ease-mac),
                    border-color 140ms var(--ease-mac),
                    box-shadow 140ms var(--ease-mac),
                    opacity 120ms var(--ease-mac);
    }
    .q-btn:active:not(.disabled) { opacity: 0.84; }
    .q-btn--outline:before { border-color: var(--border-strong) !important; }
    .q-btn--outline {
        background: var(--bg-content);
        box-shadow: var(--shadow-btn);
    }
    .q-btn--outline:hover { background: var(--bg-hover); }

    /* Mac 风格输入框与聚焦光环 */
    .q-field--outlined .q-field__control {
        border-radius: var(--control-radius);
        background: var(--bg-content);
        transition: border-color 150ms var(--ease-mac), box-shadow 150ms var(--ease-mac), background-color 150ms var(--ease-mac);
    }
    .q-field--outlined .q-field__control:before {
        border: 1px solid var(--border-strong) !important;
        transition: border-color 150ms var(--ease-mac);
    }
    .q-field--outlined .q-field__control:hover:before {
        border-color: var(--text-muted) !important;
    }
    .q-field--outlined.q-field--highlighted .q-field__control:after {
        border-width: 1px !important;
        border-color: var(--text-accent) !important;
    }
    .q-field--outlined.q-field--highlighted .q-field__control {
        box-shadow: 0 0 0 2.5px var(--focus-ring);
    }
    .q-btn:focus-visible, .q-field__native:focus-visible {
        outline: 2px solid var(--text-accent);
        outline-offset: 2px;
    }

    /* 搜索框采用 macOS 柔和填充底色 */
    .workspace-search .q-field--outlined .q-field__control,
    .settings-search.q-field--outlined .q-field__control {
        background: var(--bg-control);
        border-radius: var(--radius-md);
    }
    .workspace-search .q-field--outlined .q-field__control:before,
    .settings-search.q-field--outlined .q-field__control:before {
        border-color: transparent !important;
    }
    .workspace-search .q-field--outlined .q-field__control:hover,
    .settings-search.q-field--outlined .q-field__control:hover {
        background: var(--bg-control-hover);
    }
    .workspace-search .q-field--outlined.q-field--highlighted .q-field__control,
    .settings-search.q-field--outlined.q-field--highlighted .q-field__control {
        background: var(--bg-content);
    }
    .workspace-search .q-field__control { min-height: 32px; height: 32px; }
    .workspace-search .q-field__marginal { height: 32px; color: var(--text-muted); }
    .workspace-search .q-field__native { font-size: 13px; padding: 0; }

    /* 柔和语义徽章 */
    .mac-badge.q-badge {
        padding: 2px 7px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 500;
        line-height: 1.35;
        border: 0 !important;
    }
    .mac-badge[data-tone="muted"] { background: var(--bg-control); color: var(--text-muted); }
    .mac-badge[data-tone="accent"] { background: var(--bg-selected); color: var(--text-accent); }
    .mac-badge[data-tone="warning"] { background: rgba(245, 158, 11, 0.14); color: #b45309; }
    body.body--dark .mac-badge[data-tone="warning"] { color: #fbbf24; }
    .mac-badge[data-tone="danger"] { background: rgba(217, 45, 32, 0.12); color: var(--text-danger); }

    /* 通高三栏窗口骨架：左侧栏直通顶部，右侧为主区轻标题栏 + 中右双栏 */
    .app-shell {
        height: 100dvh;
        width: 100%;
        flex-shrink: 0;
    }
    .app-main-pane {
        display: flex;
        flex-direction: column;
        width: 100%;
        height: 100%;
        min-width: 0;
        min-height: 0;
        overflow: hidden;
        background: var(--bg-content);
    }
    .app-body {
        flex: 1;
        min-height: 0;
        width: 100%;
    }

    /* 侧栏顶部品牌带：与右侧 .app-header 等高齐平 */
    .sidebar-brand-bar {
        height: var(--toolbar-height);
        padding: 0 12px;
        gap: 8px;
        flex-shrink: 0;
        border-bottom: 1px solid var(--border-color);
    }
    .sidebar-brand-mark {
        width: 22px;
        height: 22px;
        border-radius: 6px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: -0.03em;
        color: #ffffff;
        background: linear-gradient(145deg, var(--text-accent), color-mix(in srgb, var(--text-accent) 72%, #1d1d1f));
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.16), inset 0 0.5px 0 rgba(255, 255, 255, 0.35);
        flex-shrink: 0;
    }
    .app-brand {
        font-size: 13.5px;
        font-weight: 600;
        letter-spacing: -0.015em;
        flex-shrink: 0;
    }
    .navigation-collapsed .sidebar-brand-bar {
        justify-content: center;
        padding: 0 6px;
    }
    .navigation-collapsed .app-brand { display: none; }

    /* 右侧主区顶栏：轻盈通透，不再作为割裂整页的厚后台导航栏 */
    .app-header {
        height: var(--toolbar-height);
        flex-shrink: 0;
        padding: 0 12px;
        background: var(--bg-content);
        border-bottom: 1px solid var(--border-color);
    }
    .app-view-title {
        font-size: 13px;
        font-weight: 600;
        letter-spacing: -0.01em;
        color: var(--text-primary);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    /* 顶栏居中快速命令触发胶囊 */
    .command-trigger.q-btn {
        min-height: 28px;
        height: 28px;
        min-width: 190px;
        max-width: 280px;
        padding: 0 8px 0 10px;
        border-radius: var(--radius-md);
        background: var(--bg-control);
        color: var(--text-muted);
        border: 1px solid transparent;
        font-size: 12px;
        font-weight: 400;
    }
    .command-trigger.q-btn:hover {
        background: var(--bg-control-hover);
        color: var(--text-secondary);
        border-color: var(--border-color);
    }
    .command-trigger .q-btn__content {
        width: 100%;
        flex-wrap: nowrap;
        justify-content: space-between;
        gap: 8px;
    }
    .kbd-chip {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-height: 18px;
        padding: 0 5px;
        border-radius: 4px;
        font-family: var(--font-sans);
        font-size: 10.5px;
        font-weight: 500;
        line-height: 1;
        color: var(--text-muted);
        background: var(--bg-content);
        border: 1px solid var(--border-strong);
        box-shadow: 0 1px 0 var(--border-color);
    }

    /* 命令面板（Spotlight / Obsidian Quick Switcher 风格） */
    .command-palette-dialog .q-dialog__backdrop {
        background: rgba(15, 23, 42, 0.24) !important;
        backdrop-filter: blur(3px);
    }
    body.body--dark .command-palette-dialog .q-dialog__backdrop {
        background: rgba(0, 0, 0, 0.48) !important;
    }
    .command-palette-dialog .q-dialog__inner {
        padding-top: 11vh !important;
        align-items: flex-start !important;
    }
    .command-palette-card.q-card {
        width: min(560px, calc(100vw - 32px));
        max-width: 100%;
        padding: 0 !important;
        border-radius: var(--radius-lg) !important;
        background: var(--glass-bg) !important;
        backdrop-filter: blur(24px) saturate(180%);
        -webkit-backdrop-filter: blur(24px) saturate(180%);
        border: 1px solid var(--glass-border) !important;
        box-shadow: var(--shadow-dialog) !important;
        overflow: hidden;
    }
    .command-palette-input-row {
        padding: 12px 16px;
        border-bottom: 1px solid var(--border-color);
    }
    .command-palette-input .q-field__control {
        min-height: 30px;
        height: 30px;
        background: transparent !important;
        box-shadow: none !important;
    }
    .command-palette-input .q-field__native {
        font-size: 14.5px;
        color: var(--text-primary);
        padding: 0;
    }
    .command-palette-scroll {
        height: min(360px, 52vh);
        width: 100%;
    }
    .command-palette-list { padding: 6px 8px 8px; }
    .command-palette-group-label {
        padding: 8px 10px 4px;
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 0.02em;
        color: var(--text-muted);
    }
    .command-palette-item.q-btn {
        min-height: 34px;
        padding: 5px 10px;
        border-radius: var(--radius-sm);
        color: var(--text-primary);
        font-size: 13px;
        font-weight: 400;
    }
    .command-palette-item .q-btn__content {
        width: 100%;
        min-width: 0;
        flex-wrap: nowrap;
        gap: 10px;
        justify-content: flex-start;
    }
    .command-palette-item-icon { color: var(--text-muted); }
    .command-palette-item-title { min-width: 0; font-weight: 450; }
    .command-palette-item-meta {
        font-size: 10.5px;
        font-weight: 500;
        padding: 1px 6px;
        border-radius: 4px;
        background: var(--bg-control);
        color: var(--text-muted);
    }
    .command-palette-item:hover,
    .command-palette-item[data-cp-active="true"] {
        background: var(--bg-hover);
    }
    .command-palette-item[data-cp-active="true"] .command-palette-item-icon {
        color: var(--text-accent);
    }
    .command-palette-footer {
        padding: 8px 14px;
        border-top: 1px solid var(--border-color);
        background: var(--bg-panel);
    }

    /* 侧边栏导航（Finder / Apple Notes 质感） */
    .workspace-primary, .workspace-integrations { padding: 10px 8px; flex-shrink: 0; }
    .workspace-integrations { padding-top: 6px; padding-bottom: 10px; }
    .workspace-primary .q-btn__content, .workspace-integrations .q-btn__content {
        width: 100%; min-width: 0; flex-wrap: nowrap; gap: 9px; justify-content: flex-start;
    }
    .workspace-nav-divider { height: 1px; margin: 2px 12px 4px; background: var(--border-color); flex-shrink: 0; }
    .workspace-nav-heading {
        padding: 4px 10px 3px;
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 0.02em;
        color: var(--text-muted);
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .workspace-sidebar .navigation-label { min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .workspace-sidebar .workspace-primary .q-icon, .workspace-sidebar .workspace-integrations .q-icon,
    .workspace-sidebar .library-heading .q-btn { flex-shrink: 0; }
    .workspace-nav-item {
        min-height: 31px;
        padding: 4px 10px;
        border-radius: var(--control-radius);
        font-size: 13px;
        font-weight: 450;
    }
    .workspace-nav-item:hover { background: var(--bg-control); }
    .workspace-nav-item .q-icon { font-size: 17px; opacity: 0.85; }
    .workspace-nav-active {
        background: var(--bg-selected-inactive) !important;
        color: var(--text-primary) !important;
        font-weight: 600;
    }
    .workspace-nav-active .q-icon { opacity: 1; color: var(--text-primary); }
    .workspace-sidebar .library-heading { height: 36px; border-bottom: 0; }
    .workspace-sidebar .sidebar-footer { flex-shrink: 0; border-top: 1px solid var(--border-color); padding: 0 8px; gap: 0; }
    .sidebar-mcp-badge { margin-left: auto; flex-shrink: 0; }
    .sidebar-mcp-badge-text { font-size: 11px; font-variant-numeric: tabular-nums; line-height: 1; }
    .sidebar-mcp-dot { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; background: var(--text-muted); }
    .sidebar-mcp-dot[data-state=ready] { background: var(--status-ready); box-shadow: 0 0 0 2px color-mix(in srgb, var(--status-ready) 22%, transparent); }
    .sidebar-mcp-dot[data-state=failed] { background: var(--text-danger); }
    .sidebar-mcp-dot[data-state=pending] { background: var(--text-accent); }
    .workspace-sidebar .library-footer { padding: 0 6px; border-top: 0; }
    .navigation-collapsed .workspace-primary, .navigation-collapsed .workspace-integrations { padding: 8px 6px; }
    .navigation-collapsed .workspace-nav-item { position: relative; padding: 6px; }
    .navigation-collapsed .workspace-nav-heading { display: none; }
    .navigation-collapsed .workspace-nav-divider { margin: 2px 8px; }
    .navigation-collapsed .q-btn__content { justify-content: center; gap: 0; }
    .navigation-collapsed .navigation-label, .navigation-collapsed .navigation-context { display: none; }
    .navigation-collapsed .sidebar-mcp-badge { position: absolute; top: 5px; right: 6px; margin-left: 0; }
    .navigation-collapsed .sidebar-mcp-badge-text { display: none; }
    .navigation-collapsed .sidebar-footer { padding: 6px 4px; align-items: center; }
    .navigation-collapsed .library-footer { justify-content: center; padding: 4px; }

    .app-tools .q-icon { font-size: 16px; }
    .app-tools.q-btn { font-size: 12.5px; padding: 2px 8px; }

    /* 独立桌面窗口的一体化自定义标题栏控制区（仅 pywebview 桌面窗显示，浏览器自动隐藏） */
    .window-resize-top {
        display: none;
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        height: 4px;
        z-index: 9998;
        cursor: ns-resize;
    }
    html[data-desktop-window="true"]:not([data-window-maximized="true"]) .window-resize-top {
        display: block;
    }
    html[data-desktop-window="true"] .app-header,
    html[data-desktop-window="true"] .sidebar-brand-bar {
        user-select: none;
        -webkit-user-select: none;
    }
    .window-controls-host {
        display: none;
        flex-shrink: 0;
        margin-left: 2px;
        margin-right: -4px;
    }
    html[data-desktop-window="true"] .window-controls-host {
        display: inline-flex;
        align-items: center;
    }
    .window-controls {
        display: inline-flex;
        align-items: center;
        gap: 2px;
        height: 30px;
    }
    .window-controls-divider {
        width: 1px;
        height: 16px;
        margin: 0 6px 0 4px;
        background: var(--border-strong);
        flex-shrink: 0;
    }
    .win-ctrl-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 32px;
        height: 28px;
        padding: 0;
        border: 0;
        border-radius: var(--radius-sm);
        background: transparent;
        color: var(--text-secondary);
        cursor: pointer;
        transition: background-color 120ms var(--ease-mac), color 120ms var(--ease-mac);
    }
    .win-ctrl-btn:hover {
        background: var(--bg-hover);
        color: var(--text-primary);
    }
    .win-ctrl-btn:active {
        opacity: 0.78;
    }
    .win-ctrl-close:hover {
        background: #e81123;
        color: #ffffff;
    }
    .win-ctrl-close:active {
        background: #c50f1f;
        color: #ffffff;
    }
    .win-ctrl-max .win-icon-restore { display: none; }
    html[data-window-maximized="true"] .win-ctrl-max .win-icon-maximize { display: none; }
    html[data-window-maximized="true"] .win-ctrl-max .win-icon-restore { display: block; }

    /* 毛玻璃浮层：菜单、提示、对话框 */
    .q-menu {
        background: var(--glass-bg) !important;
        backdrop-filter: blur(22px) saturate(180%);
        -webkit-backdrop-filter: blur(22px) saturate(180%);
        color: var(--text-primary);
        border: 1px solid var(--glass-border);
        border-radius: var(--radius-lg) !important;
        box-shadow: var(--shadow-popover) !important;
        padding: 5px;
        overflow-x: hidden !important;
    }
    .q-menu .q-item {
        min-height: 30px;
        margin: 1px 0;
        padding: 4px 10px;
        border-radius: var(--radius-sm);
        font-size: 13px;
        transition: background-color 110ms var(--ease-mac);
    }
    .q-menu .q-item:hover { background: var(--bg-hover); }
    .q-menu .q-separator { background: var(--border-color); margin: 4px 4px; width: auto; }
    .q-dialog__inner > .q-card {
        border: 1px solid var(--glass-border);
        border-radius: var(--radius-lg) !important;
        box-shadow: var(--shadow-dialog) !important;
        background: var(--bg-content);
    }
    .q-dialog__backdrop { background: rgba(15, 23, 42, 0.28) !important; }
    body.body--dark .q-dialog__backdrop { background: rgba(0, 0, 0, 0.55) !important; }

    .help-hint.q-btn { color: var(--text-muted); min-width: 24px; min-height: 24px; width: 24px; height: 24px; padding: 2px; flex-shrink: 0; }
    .help-hint .q-icon { font-size: 16px; }
    .help-tooltip {
        max-width: min(340px, calc(100vw - 24px));
        padding: 10px 12px;
        white-space: pre-line;
        font-size: 12.5px;
        line-height: 1.65;
        color: var(--text-primary);
        background: var(--glass-bg) !important;
        backdrop-filter: blur(18px) saturate(160%);
        -webkit-backdrop-filter: blur(18px) saturate(160%);
        border: 1px solid var(--glass-border);
        border-radius: var(--radius-md);
        box-shadow: var(--shadow-popover);
    }
    .q-tooltip:not(.help-tooltip) {
        background: rgba(29, 29, 31, 0.90) !important;
        color: #f5f5f7 !important;
        font-size: 11.5px !important;
        padding: 4px 9px !important;
        border-radius: var(--radius-sm) !important;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.18);
    }
    body.body--dark .q-tooltip:not(.help-tooltip) {
        background: rgba(52, 52, 58, 0.94) !important;
        border: 1px solid rgba(255, 255, 255, 0.10);
    }

    .app-header .q-btn, .workspace-toolbar .q-btn { min-height: var(--control-height); }
    .mcp-client-btn .q-btn__content { width: 100%; min-width: 0; flex-wrap: nowrap; justify-content: flex-start; }
    .mcp-quick-client.q-btn {
        min-height: 30px; padding: 3px 11px; border-radius: var(--control-radius);
        font-size: 12.5px; color: var(--text-primary); background: var(--bg-content);
        border: 1px solid var(--border-color); box-shadow: var(--shadow-btn);
    }
    .mcp-quick-client.q-btn:hover { background: var(--bg-hover); }
    .mcp-quick-client .q-icon { font-size: 15px; color: var(--text-muted); }
    .mcp-overview-row, .skill-overview-row {
        padding: 11px 0; border-bottom: 1px solid var(--border-color);
    }
    .mcp-overview-row:last-child, .skill-overview-row:last-child { border-bottom: 0; }
    .mcp-endpoint-url { font-family: var(--font-mono); font-size: 12px; color: var(--text-secondary); overflow-wrap: anywhere; }

    .task-activity-panel { width: 360px; max-width: calc(100vw - 32px); padding: 4px 0; }
    .task-activity-row { border-bottom: 1px solid var(--border-color); }
    .task-activity-row:last-child { border-bottom: 0; }
    .task-activity-row[data-status=failed] > .q-icon { color: var(--text-danger); }
    .task-activity-badge { font-size: 10px; min-height: 15px; }

    /* 知识列表与资料库树（去硬分割线，改 macOS 圆角内缩行） */
    .knowledge-list-item {
        border-bottom: 0;
        margin: 1px 6px;
        border-radius: var(--control-radius);
        transition: background-color 120ms var(--ease-mac);
    }
    .knowledge-evidence {
        border-left: 2px solid var(--border-strong);
        border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
        background: var(--bg-panel);
    }
    .knowledge-detail { max-width: 760px; }
    .knowledge-prose { font-size: 15.5px; line-height: 1.85; overflow-wrap: anywhere; }
    .knowledge-prose a { color: var(--text-accent); text-decoration: underline; text-underline-offset: 3px; text-decoration-color: color-mix(in srgb, var(--text-accent) 45%, transparent); }
    .knowledge-prose a:hover { text-decoration-color: var(--text-accent); }
    .knowledge-prose table { display: block; max-width: 100%; overflow-x: auto; }
    .knowledge-prose pre { max-width: 100%; overflow-x: auto; }
    @media (max-width: 760px) {
        .knowledge-prose { font-size: 15px; }
    }

    .library-catalog, .wiki-workbench { container-type: inline-size; }
    .catalog-heading.workspace-toolbar { padding: 0 10px; gap: 4px; }
    .catalog-actions .q-btn { width: 28px; min-width: 28px; }
    .export-menu-hint { padding: 8px 14px; max-width: 240px; line-height: 1.5; white-space: normal; }
    .library-view-switch {
        background: var(--bg-segment);
        border-radius: var(--radius-md);
        padding: 2px;
        gap: 2px !important;
    }
    .library-view-button.q-btn {
        min-height: 25px; min-width: 0; padding: 2px 6px; border-radius: var(--radius-sm);
        font-size: 12px; color: var(--text-muted); flex: 1 1 0;
    }
    .library-view-button[aria-pressed=true] {
        background: var(--bg-content);
        color: var(--text-primary);
        font-weight: 600;
        box-shadow: var(--shadow-segment);
    }
    .library-view-button .q-btn__content, .library-view-button .block { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .library-location { padding: 0 10px 4px 4px; min-height: 28px; }
    .library-location .q-btn { min-height: 24px; padding: 2px 6px; }

    .resource-tree { padding: 4px 6px; }
    .resource-collection-row {
        display: flex; align-items: center; gap: 5px; min-height: 31px;
        margin-bottom: 1px;
        padding: 4px 6px 4px calc(6px + var(--tree-depth, 0) * 14px);
        border-radius: var(--control-radius);
        cursor: pointer;
        transition: background-color 120ms var(--ease-mac);
    }
    .resource-tree .tree-expander { min-width: 20px; width: 20px; min-height: 22px; padding: 0; flex-shrink: 0; }
    .resource-tree .collection-tree-icon { margin-right: 0; }
    .resource-file-row.library-row {
        min-height: 31px; border-bottom: 0; border-radius: var(--control-radius);
        margin-bottom: 1px;
        padding: 4px 6px 4px calc(28px + var(--tree-depth, 0) * 14px);
    }
    .resource-tree .library-title-cell .text-xs { display: none; }
    .collection-row-action { opacity: 0; flex-shrink: 0; transition: opacity 120ms var(--ease-mac); }
    .resource-collection-row:hover .collection-row-action,
    .resource-collection-row:focus-within .collection-row-action { opacity: 1; }
    .collection-inline-editor { padding: 3px 4px 3px calc(6px + var(--tree-depth, 0) * 14px); }
    .collection-inline-editor .q-field__control { height: 30px; }
    .resource-branch-footer { padding-left: calc(28px + var(--tree-depth, 0) * 14px); }
    .resource-tree-pagination { padding: 3px 4px 7px 0; }
    .resource-tree-pagination > :first-child { min-width: 0; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    @container (max-width: 640px) {
        .resource-tree .library-row-meta { display: none; }
        .resource-tree .library-file-name { display: block; white-space: nowrap; -webkit-line-clamp: unset; }
    }
    @media (hover: none) { .collection-row-action { opacity: 1; } }
    .collection-drop-target { display: flex; align-items: center; gap: 6px; min-width: 0; width: 100%; }
    .file-drop-highlight { outline: 2px dashed var(--text-accent); outline-offset: -2px; background: var(--bg-selected); border-radius: var(--radius-md); }
    .file-drop-hint {
        position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%); z-index: 10000;
        max-width: calc(100vw - 32px); padding: 10px 18px; pointer-events: none;
        color: var(--text-primary);
        background: var(--glass-bg);
        backdrop-filter: blur(20px) saturate(180%);
        border: 1px solid var(--text-accent);
        border-radius: var(--radius-lg);
        box-shadow: var(--shadow-popover);
        font-size: 13px;
    }
    [data-catalog-row] { scroll-margin: 44px 0 8px; }
    [data-catalog-row]:focus-visible { outline: 2px solid var(--text-accent); outline-offset: -2px; }

    /* 表头与行共用列宽；窄目录把元数据移到标题下方，不丢失格式和日期。 */
    .library-grid, .library-table-header {
        display: grid;
        grid-template-columns: minmax(0, 1fr) 52px 78px 88px 28px;
        align-items: center;
        column-gap: 12px;
        width: 100%;
    }
    .library-grid-batch, .library-header-batch {
        grid-template-columns: 24px minmax(0, 1fr) 52px 78px 88px;
    }
    .library-table-header {
        padding: 7px 14px;
        background: var(--bg-panel);
        border-bottom: 1px solid var(--border-color);
        position: sticky;
        top: 0;
        z-index: 1;
    }
    .library-th { font-size: 11px; font-weight: 600; letter-spacing: 0.02em; }
    .library-row {
        cursor: pointer;
        border-bottom: 0;
        min-height: 40px;
        padding: 7px 10px;
        margin: 1px 6px;
        width: calc(100% - 12px) !important;
        border-radius: var(--control-radius);
        transition: background-color 120ms var(--ease-mac);
    }
    .resource-file-row.library-row {
        margin: 0 0 1px 0;
        width: 100% !important;
    }
    .library-file-name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; line-height: 1.48; font-weight: 500; }
    .library-row-meta { display: contents; }
    .library-row-meta > * { min-width: 0; max-width: 100%; }
    .library-col-date { font-variant-numeric: tabular-nums; }
    .library-row-action { opacity: 0; transition: opacity 120ms var(--ease-mac); }
    .library-row:hover .library-row-action, .library-row:focus-within .library-row-action { opacity: 1; }
    .source-target { background: var(--bg-selected); box-shadow: 0 0 0 8px var(--bg-selected); border-radius: var(--radius-md); }
    .library-reader-title { min-width: 0; letter-spacing: -0.01em; }
    .reader-toolbar { gap: 8px; }

    /* macOS Segmented Control（阅读/卡片切换、图谱模式切换、主题切换） */
    .reader-view-switch {
        background: var(--bg-segment);
        border: 0;
        border-radius: var(--radius-md);
        padding: 2px;
        gap: 2px;
        flex-shrink: 0;
    }
    .reader-view-switch .q-btn {
        min-height: 25px;
        padding: 2px 10px;
        border-radius: var(--radius-sm);
        font-size: 12px;
    }
    .reader-source-toggle.q-btn {
        min-height: 27px;
        padding: 2px 10px;
        border-radius: var(--control-radius);
        font-size: 12px;
        border: 1px solid var(--border-color);
    }
    .mode-active {
        background: var(--bg-hover);
        color: var(--text-primary);
        font-weight: 600;
    }
    .reader-view-switch .q-btn.mode-active {
        background: var(--bg-content);
        color: var(--text-primary);
        box-shadow: var(--shadow-segment);
    }
    .reader-source-toggle.mode-active {
        background: var(--bg-hover);
        border-color: var(--border-strong);
    }

    /* 云同步视图 */
    .cloud-sync-sidebar { border-right: 1px solid var(--border-color); }
    .cloud-sync-sidebar-header { min-height: var(--toolbar-height); padding: 0 12px; gap: 8px; border-bottom: 1px solid var(--border-color); }
    .cloud-sync-header-icon { color: var(--text-accent); font-size: 18px; }
    .cloud-sync-content { min-height: 0; }
    .cloud-sync-overview { padding: 14px; gap: 12px; }
    .cloud-sync-status { padding: 13px 14px; gap: 8px; border: 1px solid var(--border-color); border-radius: var(--radius-md); background: var(--bg-content); box-shadow: var(--shadow-card); }
    .cloud-sync-status-heading { min-height: 24px; }
    .cloud-sync-status-icon { font-size: 19px; }
    .cloud-sync-connected, .cloud-sync-result-success, .cloud-sync-log-success,
    .cloud-sync-log-transfer { color: var(--text-accent); }
    .cloud-sync-config-hint { line-height: 1.6; }
    .cloud-sync-settings-link { min-height: 32px; color: var(--text-accent); }
    .cloud-sync-divider { margin: 0; background: var(--border-color); }
    .cloud-sync-last-sync { padding: 2px 1px; }
    .cloud-sync-subtle-icon { margin-top: 1px; color: var(--text-muted); font-size: 16px; }
    .cloud-sync-stage { padding: 11px 12px; border: 1px solid var(--border-color); border-radius: var(--radius-md); background: var(--bg-content); }
    .cloud-sync-stage-spinner { margin-top: 2px; color: var(--text-accent); }
    .cloud-sync-stage-message { max-width: 100%; overflow-wrap: anywhere; line-height: 1.5; }
    .cloud-sync-result { padding: 12px; border-left: 2px solid var(--text-accent); border-radius: 0 var(--radius-md) var(--radius-md) 0; background: var(--bg-content); }
    .cloud-sync-result-icon { flex: 0 0 18px; font-size: 18px; }
    .cloud-sync-result-error, .cloud-sync-log-error { color: var(--text-danger); }
    .cloud-sync-result-time { margin-left: auto; font-variant-numeric: tabular-nums; }
    .cloud-sync-result-message { overflow-wrap: anywhere; line-height: 1.55; }
    .cloud-sync-strategy { padding: 12px 14px; border: 1px solid var(--border-color); border-radius: var(--radius-md); background: var(--bg-content); }
    .cloud-sync-strategy .q-label { line-height: 1.6; }
    .cloud-sync-action-bar { padding: 12px 14px; border-top: 1px solid var(--border-color); background: var(--bg-content); }
    .cloud-sync-primary.q-btn { min-height: 38px; border-radius: var(--radius-md); }
    .cloud-sync-log-pane { min-width: 0; }
    .cloud-sync-log-header { min-height: var(--toolbar-height); padding: 0 16px; border-bottom: 1px solid var(--border-color); }
    .cloud-sync-log-scroll { min-height: 0; }
    .cloud-sync-log-list { padding: 8px 16px; }
    .cloud-sync-log-row { min-height: 52px; padding: 11px 10px; border-bottom: 1px solid var(--border-color); border-radius: var(--radius-sm); }
    .cloud-sync-log-row:hover { background: var(--bg-hover); }
    .cloud-sync-log-icon { flex: 0 0 16px; margin-top: 2px; }
    .cloud-sync-log-info { color: var(--text-muted); }
    .cloud-sync-log-message { line-height: 1.6; overflow-wrap: anywhere; }
    .cloud-sync-log-time { font-variant-numeric: tabular-nums; }
    .cloud-sync-empty { padding: 32px; color: var(--text-muted); }

    /* 检查器抽屉与原页对照（纸张质感） */
    .file-info-drawer {
        position: absolute;
        top: var(--toolbar-height);
        right: 0;
        bottom: 0;
        width: min(340px, 100%);
        z-index: 3;
        background: var(--glass-bg) !important;
        backdrop-filter: blur(20px) saturate(170%);
        -webkit-backdrop-filter: blur(20px) saturate(170%);
        border-left: 1px solid var(--border-color);
        box-shadow: -8px 0 28px rgba(15, 23, 42, 0.08);
    }
    .source-pane { container-type: inline-size; background: var(--bg-sidebar); border-left: 1px solid var(--border-color); }
    .source-toolbar.library-heading {
        height: auto; min-height: var(--toolbar-height); padding: 6px 10px;
        flex-wrap: wrap; align-content: center; background: var(--bg-panel);
    }
    .source-toolbar > .row { flex-shrink: 0; }
    .source-caption { min-width: 0; }
    .source-page-input { width: 42px; }
    .source-page-input .q-field__control { height: 27px; }
    .source-page-input .q-field__native { padding: 0; text-align: center; font-size: 12px; font-variant-numeric: tabular-nums; }
    .source-scroll { padding: 20px; overscroll-behavior: contain; }
    .source-image {
        display: block;
        flex-shrink: 0;
        background: #ffffff;
        border-radius: 4px;
        box-shadow: var(--shadow-paper);
    }
    .source-zoom-label { min-width: 34px; text-align: center; font-variant-numeric: tabular-nums; }
    @container (max-width: 620px) {
        .source-caption { display: none; }
    }

    /* 阅读文档区（最佳行宽 760px，沉稳书卷排版） */
    .library-document { padding: 36px clamp(20px, 4vw, 52px) 64px; max-width: 760px; margin: 0 auto; }
    .library-reading-block { margin-bottom: 32px; gap: 12px; }
    .library-reading-title { font-size: 18px; line-height: 1.48; font-weight: 600; letter-spacing: -0.015em; }
    .library-block-actions { opacity: 0; transition: opacity 140ms var(--ease-mac); }
    .library-reading-block:hover .library-block-actions,
    .library-reading-block:focus-within .library-block-actions { opacity: 1; }
    .library-cards { padding: 16px 20px; background: var(--bg-panel); }
    .library-cards .chunk-sheet.q-card {
        background: var(--bg-content);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-md);
        box-shadow: var(--shadow-card);
        margin-bottom: 12px;
    }

    /* Wiki 阅读与编辑 */
    .wiki-paper { padding: 36px clamp(22px, 4.5vw, 60px) 72px; max-width: 760px; margin: 0 auto; }
    .wiki-paper .knowledge-title { font-size: 28px; line-height: 1.35; letter-spacing: -0.025em; }
    .wiki-kind-label {
        font-size: 11.5px; font-weight: 600; color: var(--text-muted);
        padding: 2px 8px; border-radius: 999px; background: var(--bg-control);
    }
    .wiki-summary { font-size: 16.5px; line-height: 1.75; padding: 8px 0 18px; color: var(--text-secondary); }
    .wiki-empty { gap: 14px; padding-top: 16vh; }
    .wiki-reader-inspector { width: 300px; flex-shrink: 0; border-left: 1px solid var(--border-color); background: var(--bg-panel); }
    .wiki-reader-inspector .knowledge-evidence { padding: 12px 12px 12px 12px; }
    .wiki-reader-inspector .knowledge-links { margin-top: 16px; }
    .editor-command-bar { padding: 8px 16px; border-bottom: 1px solid var(--border-color); flex-shrink: 0; background: var(--bg-panel); }
    .editor-draft-status { min-width: 0; max-width: 240px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .editor-draft-status[data-state=unsaved] { color: var(--text-primary); }
    .editor-draft-status:is([data-state=failed], [data-state=conflict], [data-state=uncertain]) { color: var(--text-danger); }
    .markdown-toolbar { border-top: 1px solid var(--border-color); border-bottom: 1px solid var(--border-color); padding: 4px 0; }
    .wiki-editor-layout { display: grid; grid-template-columns: minmax(0, 1fr) 264px; width: 100%; min-height: 100%; }
    .wiki-editor-paper { padding: 28px clamp(20px, 4vw, 56px) 60px; gap: 16px; }
    .wiki-title-input .q-field__native { font-size: 28px; font-weight: 600; line-height: 1.45; letter-spacing: -0.02em; }
    .wiki-summary-input textarea { font-size: 15.5px; line-height: 1.7; color: var(--text-secondary); }
    .wiki-editor-body textarea { min-height: 48vh; font-family: var(--font-mono); font-size: 14.5px; line-height: 1.85; }
    .wiki-editor-properties { padding: 20px; gap: 18px; background: var(--bg-panel); border-left: 1px solid var(--border-color); }
    .editor-feedback:empty { display: none; }
    .editor-feedback:not(:empty) { padding: 14px 16px; background: var(--bg-panel); border-left: 2px solid var(--text-accent); border-radius: 0 var(--radius-sm) var(--radius-sm) 0; }

    @container (max-width: 640px) {
        .library-table-header { display: none; }
        .library-grid { grid-template-columns: minmax(0, 1fr) 28px; align-items: start; row-gap: 4px; }
        .library-grid-batch { grid-template-columns: 24px minmax(0, 1fr); }
        .library-title-cell { grid-column: 1; grid-row: 1; }
        .library-file-name {
            display: -webkit-box;
            -webkit-box-orient: vertical;
            -webkit-line-clamp: 2;
            white-space: normal;
            overflow-wrap: anywhere;
        }
        .library-row-meta {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 4px 12px;
            grid-column: 1 / -1;
            grid-row: 2;
            padding-left: 24px;
        }
        .library-grid-batch .library-title-cell, .library-grid-batch .library-row-meta { grid-column: 2; }
        .library-row-check { grid-column: 1; grid-row: 1; }
        .library-row-action { grid-column: 2; grid-row: 1; }
    }
    @container (max-width: 800px) {
        .wiki-reader-inspector { position: absolute; right: 0; top: 0; width: min(320px, 90%); z-index: 2; box-shadow: -8px 0 28px rgba(15, 23, 42, 0.10); }
        .wiki-editor-layout { grid-template-columns: 1fr; }
        .wiki-editor-properties { border-left: 0; border-top: 1px solid var(--border-color); }
        .editor-command-bar { flex-wrap: wrap; }
        .editor-draft-status { order: 10; flex-basis: 100%; max-width: none; }
    }
    @media (max-width: 880px) {
        .command-trigger.q-btn { min-width: 120px; }
    }
    @media (max-width: 760px) {
        .app-tools { font-size: 12px; }
        .app-tools .q-icon { display: none; }
        .app-header { gap: 4px; padding: 0 8px; }
        .command-trigger.q-btn { min-width: auto; padding: 0 8px; }
        .command-trigger-label, .command-trigger .kbd-chip { display: none; }
    }
    @media (hover: none), (prefers-reduced-motion: reduce) {
        .library-block-actions, .library-row-action { opacity: 1; transition: none; }
    }

    /* 静默发丝 Splitter 分隔条 */
    .workspace-splitter > .q-splitter__panel {
        overflow: hidden;
        min-width: 0;
    }
    .workspace-splitter > .q-splitter__before > .nicegui-column {
        width: 100%;
    }
    .results-splitter > .q-splitter__before { max-width: max(220px, calc(100% - 280px)); }
    .results-splitter > .q-splitter__after { container-type: inline-size; }
    @container (max-width: 560px) {
        .workspace-content:has(.source-pane) { flex-direction: column; }
        .workspace-content:has(.source-pane) > .reader-panel,
        .workspace-content > .source-pane { width: 100%; height: 50%; min-height: 0; flex: 1; }
        .workspace-content > .source-pane { border-left: 0; border-top: 1px solid var(--border-color); }
    }
    .workspace-splitter > .q-splitter__separator {
        background: var(--border-color);
        transition: background-color 180ms var(--ease-mac) 80ms;
    }
    .workspace-splitter > .q-splitter__separator:hover,
    .workspace-splitter > .q-splitter__separator:active {
        background: var(--text-accent);
    }

    .library-heading {
        height: var(--toolbar-height);
        flex-shrink: 0;
        border-bottom: 1px solid var(--border-color);
    }
    .workspace-toolbar {
        min-height: var(--toolbar-height);
        padding: 0 12px;
        gap: 6px;
        background: var(--bg-panel);
        flex-wrap: nowrap;
    }
    .reader-panel > .workspace-toolbar {
        background: var(--bg-content);
    }
    .workspace-toolbar .q-btn { border-radius: var(--control-radius); }
    .workspace-section-label {
        padding: 6px 10px 4px;
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 0.02em;
        color: var(--text-muted);
    }
    .workspace-utilities { max-height: 45vh; overflow-y: auto; flex-shrink: 0; }
    .workspace-tools > .q-expansion-item__container > .q-item {
        min-height: 32px;
        padding: 4px 10px;
        border-radius: var(--control-radius);
        color: var(--text-secondary);
        font-size: 13px;
    }
    .workspace-tools .q-item__section--avatar { min-width: 30px; }
    .workspace-tools .q-icon { font-size: 17px; }
    .workspace-list-item {
        padding: 8px 10px;
        margin: 1px 6px;
        border-radius: var(--control-radius);
        cursor: pointer;
        transition: background-color 120ms var(--ease-mac);
    }
    .workspace-list-title { font-size: 13px; line-height: 1.48; font-weight: 500; }
    .workspace-document { padding: 32px clamp(18px, 4vw, 56px); }

    /* Zotero 工作台 */
    .zotero-workbench { container-type: inline-size; }
    .zotero-workbench .q-btn, .zotero-workbench .q-field__control { border-radius: var(--control-radius); }
    .zotero-library-header { padding: 0 12px; gap: 6px; }
    .zotero-library-icon, .zotero-detail-icon { color: var(--text-muted); font-size: 17px; }
    .zotero-connection {
        flex-shrink: 0;
        padding: 10px 14px 11px;
        gap: 4px;
        background: var(--bg-content);
        border-bottom: 1px solid var(--border-color);
    }
    .zotero-connection-top { gap: 7px; min-width: 0; }
    .zotero-connection-icon { flex: 0 0 16px; margin-top: 1px; font-size: 16px; color: var(--text-accent); }
    .zotero-library-type { margin-left: auto; white-space: nowrap; }
    .zotero-write-status { line-height: 1.45; overflow-wrap: anywhere; }
    .zotero-server-id { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .zotero-error:not(:empty) { margin-top: 4px; padding: 7px 9px; background: var(--bg-panel); border-radius: var(--control-radius); }
    .zotero-filters { flex-shrink: 0; padding: 12px; gap: 8px; border-bottom: 1px solid var(--border-color); }
    .zotero-search-row .q-field__control { background: var(--bg-content); }
    .zotero-search-button.q-btn { min-height: 36px; padding: 4px 10px; }
    .zotero-filters .q-field__control { min-height: 36px; }
    .zotero-filters .q-field__native { min-width: 0; font-size: 13px; }
    .zotero-filters > .q-label { padding-top: 1px; line-height: 1.5; }
    .zotero-results-header { min-height: 38px; border-bottom: 1px solid var(--border-color); }
    .zotero-results-header .q-checkbox { min-height: 34px; }
    .zotero-item {
        min-height: 62px;
        padding: 9px 10px !important;
        margin: 2px 6px;
        border-radius: var(--control-radius);
        align-items: center !important;
        border: 0;
        transition: background-color 120ms var(--ease-mac);
    }
    .zotero-item:hover { background: var(--bg-hover); }
    .zotero-item-active { background: var(--bg-selected-inactive); }
    .zotero-item .q-checkbox { align-self: center; min-width: 32px; min-height: 38px; }
    .zotero-item .q-btn { min-height: 42px; }
    .zotero-item .q-btn__content { width: 100%; justify-content: flex-start; }
    .zotero-item-title { font-weight: 500; }
    .zotero-results > .q-label { padding: 20px 16px; line-height: 1.65; }
    .zotero-results > .q-row:last-child { min-height: 46px; border-top: 1px solid var(--border-color); }
    .zotero-selection-bar { padding: 9px 12px 10px; border-top: 1px solid var(--border-color); background: var(--bg-content); }
    .zotero-selection-count { padding: 0 2px; font-variant-numeric: tabular-nums; }
    .zotero-selection-actions { flex-wrap: nowrap; }
    .zotero-selection-actions .q-btn { min-height: 34px; }
    .zotero-import-action { flex: 1; background: var(--text-accent); color: #ffffff !important; }
    body.body--dark .zotero-import-action:not(.q-btn--disabled) { background: var(--text-accent); color: #ffffff !important; }
    .zotero-import-action.q-btn--disabled { background: var(--bg-hover) !important; color: var(--text-muted) !important; }
    .zotero-detail-header { padding: 0 16px; gap: 12px; }
    .zotero-detail-hint { white-space: nowrap; }
    .zotero-paper { max-width: 820px; padding: 34px clamp(24px, 4cqw, 56px) 64px; margin: 0 auto; }
    .zotero-record { gap: 0; overflow-wrap: anywhere; }
    .zotero-record-title { font-size: 26px; font-weight: 600; line-height: 1.38; letter-spacing: -0.025em; text-wrap: pretty; }
    .zotero-record-meta { margin-top: 10px; }
    .zotero-type-chip { max-width: 100%; padding: 3px 9px; border-radius: 999px; background: var(--bg-control); color: var(--text-secondary); font-size: 11.5px; font-weight: 500; overflow-wrap: anywhere; }
    .zotero-record-actions { margin-top: 18px; margin-bottom: 20px; }
    .zotero-record-actions .q-btn { min-height: 32px; padding: 4px 11px; color: var(--text-secondary); }
    .zotero-record-actions .q-btn--outline { color: var(--text-primary); background: var(--bg-content); }
    .zotero-record-actions a { display: inline-flex; min-height: 32px; align-items: center; padding: 4px 10px; border-radius: var(--control-radius); font-size: 13px; }
    .zotero-tabs { flex-wrap: nowrap; gap: 4px; margin: 0 0 20px; border-bottom: 1px solid var(--border-color); }
    .zotero-tabs .q-btn { position: relative; min-height: 38px; padding: 6px 12px; border-radius: var(--radius-sm) var(--radius-sm) 0 0; color: var(--text-muted); }
    .zotero-tab-active { color: var(--text-primary) !important; font-weight: 600; background: transparent; }
    .zotero-tab-active:after { position: absolute; right: 10px; bottom: -1px; left: 10px; height: 2px; border-radius: 2px; background: var(--text-accent); content: ""; }
    .zotero-record > .q-row + .q-row { margin-top: 2px; }
    .zotero-record > .q-label { max-width: 100%; overflow-wrap: anywhere; }
    .zotero-authors { margin-bottom: 20px; font-size: 14.5px; line-height: 1.65; }
    .zotero-field-heading { font-weight: 600; }
    .zotero-abstract, .zotero-reading-block { margin: 0 0 20px; padding: 16px 18px; border-left: 2px solid var(--border-strong); border-radius: 0 var(--radius-md) var(--radius-md) 0; background: var(--bg-panel); }
    .zotero-reading-copy { line-height: 1.8; overflow-wrap: anywhere; }
    .zotero-record-fields { margin-top: 8px; border-top: 1px solid var(--border-color); }
    .zotero-field { display: grid; grid-template-columns: minmax(120px, 180px) minmax(0, 1fr); gap: 20px; padding: 11px 0; border-bottom: 1px solid var(--border-color); }
    .zotero-field-key { padding-top: 2px; overflow-wrap: anywhere; }
    .zotero-field-value { line-height: 1.65; overflow-wrap: anywhere; }
    .zotero-child { min-height: 52px; padding: 10px 0; border-bottom: 1px solid var(--border-color); }
    .zotero-child .q-btn { min-height: 34px; }
    .zotero-empty { padding: 64px 24px; gap: 10px; text-align: center; }
    .zotero-empty-icon { margin-bottom: 4px; color: var(--text-muted); font-size: 32px; opacity: 0.72; }
    .zotero-empty-title { font-size: 15.5px; font-weight: 500; color: var(--text-secondary); }
    .zotero-empty-hint { max-width: 340px; line-height: 1.75; }
    @container (max-width: 500px) {
        .zotero-detail-header { padding: 0 10px; gap: 6px; }
        .zotero-detail-hint { max-width: 45%; overflow: hidden; text-overflow: ellipsis; }
        .zotero-paper { padding: 24px 20px 48px; }
        .zotero-record-title { font-size: 22px; }
        .zotero-tabs { overflow-x: auto; }
        .zotero-tabs .q-btn { flex-shrink: 0; padding-right: 9px; padding-left: 9px; }
        .zotero-field { grid-template-columns: minmax(0, 1fr); gap: 5px; }
        .zotero-field-key { font-weight: 500; }
    }
    [data-zotero-browser] .library-footer { height: auto; align-items: stretch; }

    /* macOS System Settings 风格偏好设置：柔和灰画布 + 白色圆角分组卡片 */
    .settings-workspace { container-type: inline-size; background: var(--bg-panel) !important; }
    .settings-navigation .workspace-toolbar, .settings-workspace > .workspace-toolbar {
        height: var(--toolbar-height); flex-shrink: 0; border-bottom: 1px solid var(--border-color);
        align-items: center; background: var(--bg-content);
    }
    .settings-navigation .workspace-toolbar { background: var(--bg-panel); }
    .settings-nav-heading { padding: 12px 10px 4px; color: var(--text-muted); font-size: 11px; font-weight: 600; letter-spacing: 0.02em; }
    .settings-nav-item.q-btn {
        width: 100%; min-height: 32px; padding: 5px 10px;
        border-radius: var(--control-radius); color: var(--text-secondary); font-size: 13px;
    }
    .settings-nav-item:hover { background: var(--bg-control); }
    .settings-nav-item .q-btn__content { width: 100%; min-width: 0; flex-wrap: nowrap; gap: 8px; }
    .settings-nav-item .q-icon { font-size: 16px; color: var(--text-muted); }
    .settings-nav-active { background: var(--bg-selected-inactive) !important; color: var(--text-primary) !important; font-weight: 600; }
    .settings-nav-active .q-icon { color: var(--text-primary); }
    .settings-dirty { font-size: 10px; color: var(--text-muted); flex-shrink: 0; font-weight: 400; }
    .settings-scroll .q-scrollarea__content { padding: 0; }
    .settings-form { --settings-label-width: 210px; max-width: 820px; margin: 0 auto; padding: 24px 28px 40px; }
    .settings-section-heading { width: 100%; gap: 4px; margin: 22px 0 8px 4px; }
    .settings-section-heading:first-child { margin-top: 0; }
    .settings-group-card {
        width: 100%;
        padding: 2px 18px;
        margin-bottom: 14px;
        background: var(--bg-content);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-lg);
        box-shadow: var(--shadow-card);
    }
    .settings-group-card > .setting-row:last-child,
    .settings-group-card > div:last-child > .setting-row:last-child {
        border-bottom: 0;
    }
    .setting-row {
        width: 100%; flex-wrap: nowrap; align-items: flex-start; gap: 24px;
        padding: 13px 0; border-bottom: 1px solid var(--border-color);
    }
    .setting-label { width: var(--settings-label-width); flex-shrink: 0; gap: 4px; padding-top: 5px; }
    .setting-title { font-size: 13px; line-height: 1.5; font-weight: 500; color: var(--text-primary); }
    .setting-hint { font-size: 12px; line-height: 1.6; color: var(--text-muted); overflow-wrap: anywhere; }
    .setting-control { flex: 1; min-width: 0; gap: 6px; }
    .settings-form .q-field--dense .q-field__control, .settings-form .q-field--dense .q-field__marginal {
        min-height: 33px; height: 33px; border-radius: var(--control-radius);
    }
    .settings-form .q-field--dense .q-field__native { min-height: 33px; padding-top: 3px; padding-bottom: 3px; font-size: 13px; }
    .settings-number { width: 176px; max-width: 100%; }
    .settings-form .q-btn { min-height: 30px; border-radius: var(--control-radius); font-size: 12.5px; }
    .settings-form .q-btn-group {
        width: fit-content; max-width: 100%; padding: 2px; gap: 2px;
        border: 0; border-radius: var(--radius-md); background: var(--bg-segment); box-shadow: none;
    }
    .settings-form .q-btn-group .q-btn {
        min-height: 27px; padding: 3px 12px; border-radius: var(--radius-sm); font-size: 12.5px; color: var(--text-muted);
    }
    .settings-form .q-btn-group .q-btn.bg-primary {
        background: var(--bg-content) !important;
        color: var(--text-primary) !important;
        font-weight: 600;
        box-shadow: var(--shadow-segment);
    }
    .settings-provider { width: 360px; max-width: 100%; }
    /* QSelect 用 label 为内部 combobox 命名；可见标签已在左列。 */
    .settings-provider .q-field__label { display: none; }
    .settings-form .settings-provider.q-field--labeled .q-field__control-container { padding-top: 0; }
    .settings-language { max-width: 280px; }
    .settings-field-actions { width: 100%; padding-left: calc(var(--settings-label-width) + 24px); gap: 6px; margin: 4px 0 8px; }
    .settings-connection-test { width: 100%; align-items: center; flex-wrap: nowrap; gap: 10px; padding: 14px 0; }
    .settings-advanced { margin-top: 0; border-top: 1px solid var(--border-color); }
    .settings-advanced:first-child { margin-top: 0; border-top: 0; }
    .settings-advanced > .q-expansion-item__container > .q-item {
        min-height: 44px;
        padding: 10px 8px;
        margin: 2px -8px;
        border-radius: var(--radius-md);
        align-items: center;
        font-size: 13px;
        color: var(--text-secondary);
        transition: background-color 120ms var(--ease-mac);
    }
    .settings-advanced > .q-expansion-item__container > .q-expansion-item__content > div,
    .settings-advanced > .q-expansion-item__container > .q-expansion-item__content > .q-card,
    .settings-advanced > .q-expansion-item__container > .q-expansion-item__content > .q-card > .q-card__section {
        padding: 4px 0 12px 0 !important;
        background: transparent !important;
        box-shadow: none !important;
    }
    .settings-advanced .q-item__section--avatar { min-width: 28px; padding-right: 8px; }
    .settings-advanced .q-item__section--avatar .q-icon { font-size: 17px; }
    .settings-advanced .q-item__section--side {
        padding-left: 8px;
        align-items: center;
        justify-content: center;
    }
    .settings-privacy-note { padding: 10px 0 2px; line-height: 1.6; }
    .settings-path { overflow-wrap: anywhere; user-select: text; }
    .mcp-config-code, .mcp-config-code * { user-select: text !important; -webkit-user-select: text !important; }
    .settings-effect-note {
        flex-shrink: 0; width: 100%; padding: 10px 20px; font-size: 12px; line-height: 1.65;
        color: var(--text-secondary); background: var(--bg-content); border-bottom: 1px solid var(--border-color); white-space: pre-line;
    }
    .settings-save-bar {
        flex-shrink: 0; min-height: 58px; padding: 10px 20px; background: var(--bg-content);
        border-top: 1px solid var(--border-color);
    }
    .settings-connection-test .q-btn { padding: 4px 12px; }
    .settings-save-bar .q-btn { border-radius: var(--control-radius); font-size: 12.5px; padding: 4px 13px; }
    .results-splitter.tool-full-width > .q-splitter__before,
    .results-splitter.tool-full-width > .q-splitter__separator { display: none; }
    .results-splitter.tool-full-width > .q-splitter__after { width: 100%; }
    @container (max-width: 650px) {
        .settings-form { padding: 18px 16px 28px; }
        .settings-group-card { padding: 2px 14px; }
        .setting-row { flex-direction: column; gap: 9px; }
        .setting-label { width: 100%; padding-top: 0; }
        .setting-control { width: 100%; flex: auto; }
        .settings-field-actions, .settings-service .settings-field-actions { padding-left: 0; }
    }
    @media (pointer: coarse) {
        .settings-nav-item.q-btn, .settings-workspace .q-btn { min-height: 44px; }
    }

    .knowledge-title { font-size: 26px; font-weight: 600; line-height: 1.38; letter-spacing: -0.02em; }
    .knowledge-metadata { border-bottom: 1px solid var(--border-color); padding-bottom: 12px; }
    .knowledge-links { border-top: 1px solid var(--border-color); }
    .knowledge-links .q-item { min-height: 34px; padding-left: 4px; border-radius: var(--radius-sm); font-size: 13px; }
    .chunk-sheet.q-card {
        border: 0;
        border-bottom: 1px solid var(--border-color);
        border-radius: 0;
        box-shadow: none;
        background: transparent;
    }
    .chunk-sheet .chunk-heading { border: 0; }
    .editor-dialog { padding: 0; gap: 0; border-radius: var(--radius-lg); }
    .editor-header, .editor-footer { padding: 14px 20px; }
    .editor-header { border-bottom: 1px solid var(--border-color); }
    .editor-footer { border-top: 1px solid var(--border-color); }
    .editor-fields { padding: 20px; gap: 16px; overflow-y: auto; }
    .editor-body textarea { min-height: 280px; font-family: var(--font-mono); line-height: 1.75; }
    .theme-danger { color: var(--text-danger); }
    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after { transition-duration: 0.01ms !important; }
    }
    .library-footer {
        height: var(--toolbar-height);
        flex-shrink: 0;
        align-items: center;
        border-top: 1px solid var(--border-color);
    }
    .collection-tree .q-tree__node-header { border-radius: var(--control-radius); padding: 5px 4px; }
    .collection-tree .q-tree__node-header.q-tree__node--selected { background: var(--bg-selected-inactive); }
    .collection-tree .q-tree__node-header:focus-visible,
    [role="button"]:focus-visible { outline: 2px solid var(--text-accent); outline-offset: -2px; }
    .collection-tree .q-tree__node-header-content {
        color: var(--text-primary); min-width: 0; flex-wrap: nowrap; font-size: 0.8125rem;
    }
    .collection-tree-icon { flex-shrink: 0; margin-right: 4px; }
    .collection-tree-label { display: flex; align-items: center; flex: 1; min-width: 0; gap: 4px; }
    .collection-tree-name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .collection-tree-count { flex-shrink: 0; white-space: nowrap; font-size: 11.5px; font-variant-numeric: tabular-nums; color: var(--text-muted); }
    .breadcrumb-label { max-width: 100%; }
    .breadcrumb-label .q-btn__content { overflow-wrap: anywhere; }

    html, body {
        overflow: hidden !important;
        height: 100vh !important;
        margin: 0 !important;
        padding: 0 !important;
    }
    .nicegui-content {
        height: 100vh !important;
        overflow: hidden !important;
        padding: 0 !important;
        gap: 0 !important;
        background-color: var(--bg-content);
    }

    /* Markdown 阅读排版（Apple / Bear 风格） */
    .chunk-content h1, .chunk-content h2, .chunk-content h3 {
        color: var(--text-primary) !important;
        letter-spacing: -0.015em;
    }
    .chunk-content h1 {
        font-size: 1.25rem !important;
        line-height: 1.55 !important;
        font-weight: 600 !important;
        margin-top: 0.5rem !important;
        margin-bottom: 0.45rem !important;
    }
    .chunk-content h2 {
        font-size: 1.08rem !important;
        line-height: 1.48 !important;
        font-weight: 600 !important;
        margin-top: 0.45rem !important;
        margin-bottom: 0.4rem !important;
    }
    .chunk-content h3 {
        font-size: 0.98rem !important;
        font-weight: 600 !important;
        margin-top: 0.35rem !important;
        margin-bottom: 0.35rem !important;
    }
    .chunk-content p {
        font-size: 0.875rem !important;
        color: var(--text-secondary) !important;
        margin-bottom: 0.5rem !important;
        white-space: pre-wrap !important;
    }
    .chunk-content ul, .chunk-content ol {
        font-size: 0.875rem !important;
        padding-left: 1.4rem !important;
        margin-bottom: 0.5rem !important;
        color: var(--text-secondary) !important;
    }
    .chunk-content blockquote {
        margin: 0.75rem 0 !important;
        padding: 0.55rem 0.95rem !important;
        border-left: 3px solid var(--border-strong) !important;
        background: var(--bg-panel) !important;
        border-radius: 0 var(--radius-sm) var(--radius-sm) 0 !important;
        color: var(--text-secondary) !important;
    }
    .chunk-content code {
        font-family: var(--font-mono) !important;
        font-size: 0.82em !important;
        background-color: var(--code-bg) !important;
        color: var(--code-text) !important;
        padding: 0.12rem 0.35rem !important;
        border-radius: 5px !important;
    }
    .chunk-content pre {
        font-family: var(--font-mono) !important;
        font-size: 0.82rem !important;
        line-height: 1.65 !important;
        background-color: var(--pre-bg) !important;
        color: var(--pre-text) !important;
        padding: 0.85rem 1rem !important;
        border: 1px solid var(--border-color) !important;
        border-radius: var(--radius-md) !important;
        overflow-x: hidden !important;
        white-space: pre-wrap !important;
        word-wrap: break-word !important;
    }
    .chunk-content pre code {
        background: transparent !important;
        color: inherit !important;
        padding: 0 !important;
        border-radius: 0 !important;
    }
    .chunk-content hr {
        border: 0 !important;
        border-top: 1px solid var(--border-color) !important;
        margin: 1.4em 0 !important;
    }

    .chunk-content.library-reading-body :is(p, ul, ol) {
        font-size: 15.5px !important;
        line-height: 1.85 !important;
        color: var(--text-primary) !important;
        margin-bottom: 0.85em !important;
    }

    /* Wiki 使用文档排版，不继承切片管理视图的小字号。 */
    .chunk-content.knowledge-prose p,
    .chunk-content.knowledge-prose ul,
    .chunk-content.knowledge-prose ol {
        font-size: 1em !important;
        line-height: 1.85 !important;
        color: var(--text-primary) !important;
        margin-bottom: 1em !important;
    }
    .chunk-content.knowledge-prose h1 { font-size: 1.65em !important; letter-spacing: -0.025em; }
    .chunk-content.knowledge-prose h2 { font-size: 1.32em !important; letter-spacing: -0.02em; }
    .chunk-content.knowledge-prose h3 { font-size: 1.12em !important; }
    .chunk-content.knowledge-prose :is(h1, h2, h3) {
        line-height: 1.45 !important;
        margin-top: 1.55em !important;
        margin-bottom: 0.65em !important;
    }

    /* 切片卡片内容区域 - 禁止水平滚动 */
    .chunk-content {
        overflow-x: hidden !important;
        overflow: hidden !important;
        word-wrap: break-word !important;
        overflow-wrap: break-word !important;
        word-break: break-word !important;
        max-width: 100% !important;
        width: 100% !important;
        user-select: text !important;
        -webkit-user-select: text !important;
        -moz-user-select: text !important;
        -ms-user-select: text !important;
        cursor: text !important;
    }
    .chunk-content * {
        max-width: 100% !important;
        word-wrap: break-word !important;
        overflow-wrap: break-word !important;
        word-break: break-word !important;
        user-select: text !important;
        -webkit-user-select: text !important;
        -moz-user-select: text !important;
        -ms-user-select: text !important;
    }
    .chunk-content a {
        overflow-wrap: anywhere !important;
        cursor: pointer !important;
    }
    .chunk-content button {
        cursor: pointer !important;
        user-select: none !important;
    }

    /* Apple / Notion 风格轻量表格（去粗竖框，保留横向发丝线与柔和表头） */
    .chunk-content table {
        width: 100% !important;
        max-width: 100% !important;
        border-collapse: collapse !important;
        margin: 0.75rem 0 !important;
        font-size: 0.875rem !important;
        display: block !important;
        overflow-x: auto !important;
        overflow-wrap: normal !important;
        word-break: normal !important;
    }
    .chunk-content table::-webkit-scrollbar { display: block; height: 6px; }
    .chunk-content table::-webkit-scrollbar-track { background: transparent; }
    .chunk-content table::-webkit-scrollbar-thumb { background: var(--scrollbar-thumb); border-radius: 999px; }
    .chunk-content :is(th, td) {
        min-width: 7.5rem;
        max-width: none !important;
        vertical-align: top;
        white-space: normal !important;
    }
    .chunk-content :is(th, td), .chunk-content :is(th, td) * {
        word-break: normal !important;
        overflow-wrap: normal !important;
        word-wrap: normal !important;
    }
    .chunk-content th {
        background-color: var(--bg-panel) !important;
        color: var(--text-primary) !important;
        font-weight: 600 !important;
        padding: 0.55rem 0.7rem !important;
        border: 0 !important;
        border-bottom: 1.5px solid var(--border-strong) !important;
        text-align: left !important;
    }
    .chunk-content td {
        color: var(--text-secondary) !important;
        padding: 0.55rem 0.7rem !important;
        border: 0 !important;
        border-bottom: 1px solid var(--border-color) !important;
        text-align: left !important;
    }
    .chunk-content tr:last-child td { border-bottom: 0 !important; }
    .chunk-content > div:has(> table) {
        overflow-x: auto !important;
        max-width: 100% !important;
    }

    /* 滚动区内容层锁死为栏宽 */
    .nicegui-scroll-area .q-scrollarea__content {
        width: 100% !important;
        max-width: 100% !important;
    }
    .truncate {
        min-width: 0 !important;
        max-width: 100% !important;
    }
    .scroll-flush .q-scrollarea__content {
        padding: 0 !important;
        gap: 0 !important;
    }

    /* 主题化样式类 */
    .theme-sidebar { background-color: var(--bg-sidebar); border-color: var(--border-color); }
    .theme-panel { background-color: var(--bg-panel); border-color: var(--border-color); }
    .theme-content { background-color: var(--bg-content); }
    .theme-card { background-color: var(--bg-card); border-color: var(--border-color); }
    .theme-hover:hover { background-color: var(--bg-hover); }
    /* 列表选中只用克制的底色区分，不加左侧强调条（对齐资料库的文件选中效果）。 */
    .theme-selected { background-color: var(--bg-selected-inactive); }
    .theme-border { border-color: var(--border-color); }
    .theme-text { color: var(--text-primary); }
    .theme-text-secondary { color: var(--text-secondary); }
    .theme-text-muted { color: var(--text-muted); }
    .theme-text-accent { color: var(--text-accent); }
    .theme-card-shadow { box-shadow: var(--shadow-card); }
    .theme-card-divider { border-bottom: 1px solid var(--border-color); }
    .theme-border-soft { border-color: var(--border-color); }

    /* 图谱右栏与浮动毛玻璃控件 */
    .graph-workbench { container-type: inline-size; position: relative; }
    .graph-exploration { position: relative; overflow: hidden; }
    .graph-map { overflow: hidden; }
    .graph-inspector {
        flex: 0 0 330px; width: 330px; max-width: 100%; min-width: 0;
        border-left: 1px solid var(--border-color); background: var(--bg-content); z-index: 3;
    }
    .graph-inspector-content { padding: 18px; gap: 12px; }
    .graph-inspector .graph-detail-title { font-size: 20px; }
    .graph-inspector .graph-detail-primary { margin: 14px 0; gap: 4px; }
    .graph-inspector .graph-summary { font-size: 14px; }
    .graph-inspector .graph-detail .knowledge-evidence { padding: 12px; }
    .graph-scope-switch .mode-active { background: var(--bg-selected); color: var(--text-accent); }
    .graph-scope-switch { min-width: 0; flex-wrap: wrap; flex: 0 1 auto; }
    .graph-toolbar > .q-btn { flex-shrink: 0; }
    .graph-toolbar > .q-space { min-width: 0; }
    .graph-loading-slot { width: 20px; height: 20px; flex: 0 0 20px; }
    .graph-toolbar .q-btn__content { white-space: normal; }
    .graph-filter-menu { width: 300px; max-width: calc(100vw - 24px); padding: 14px; display: flex; flex-direction: column; gap: 12px; }
    .graph-filter-summary { flex-shrink: 0; padding: 6px 12px; gap: 8px; border-bottom: 1px solid var(--border-color); }
    .graph-hierarchy-select { width: 190px; min-width: 140px; }
    .graph-load-actions { pointer-events: auto; }
    .graph-stats .q-btn { pointer-events: auto; }
    .graph-load-actions .q-btn { min-height: 28px; font-size: 12px; }
    @container (max-width: 880px) {
        .graph-inspector { position: absolute; right: 0; top: 0; bottom: 0; box-shadow: -8px 0 28px rgba(15, 23, 42, 0.12); }
    }
    .graph-header { gap: 8px; }
    .graph-space-picker { flex: 0 1 220px; min-width: 80px; }
    .graph-space-picker .q-field__control, .graph-space-picker .q-field__marginal {
        height: var(--control-height); min-height: var(--control-height);
    }
    .graph-space-picker .q-field__native { min-height: var(--control-height); padding: 0; font-size: 13px; font-weight: 500; }
    .graph-space-picker .q-field__native > span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .graph-space-actions.q-btn { width: 30px; padding: 0; flex-shrink: 0; color: var(--text-muted); }
    .graph-workbench .q-field--outlined .q-field__control { border-radius: var(--control-radius); }
    .graph-workbench .q-btn { font-size: 13px; border-radius: var(--control-radius); }
    .graph-workbench .q-btn .q-icon { font-size: 17px; }
    .graph-toolbar {
        flex-shrink: 0; flex-wrap: wrap; gap: 8px 12px; padding: 8px 12px;
        background: var(--bg-panel); border-bottom: 1px solid var(--border-color);
    }
    .graph-mode-switch {
        margin-left: auto; flex-shrink: 0; padding: 2px; gap: 2px;
        border: 0; border-radius: var(--radius-md); background: var(--bg-segment);
    }
    .graph-workbench .graph-mode-switch .q-btn {
        min-height: 26px; padding: 3px 10px; border-radius: var(--radius-sm);
        color: var(--text-muted); font-size: 12px;
    }
    .graph-mode-switch .q-btn.mode-active {
        background: var(--bg-hover); color: var(--text-primary); box-shadow: var(--shadow-segment);
    }
    .graph-scope-action { color: var(--text-secondary); flex-shrink: 0; }
    .graph-filters { flex: 1 1 360px; min-width: 0; gap: 8px; }
    .graph-toolbar .graph-control { flex: 1 1 104px; min-width: 104px; }
    .graph-control .q-field__control { background: var(--bg-content); }
    .graph-control .q-field__native { font-size: 12px; overflow-wrap: anywhere; }
    .graph-view-actions { margin-left: auto; flex-shrink: 0; gap: 2px; }
    .graph-view-actions .q-btn, .graph-canvas-tools .q-btn { min-width: 30px; min-height: 30px; padding: 4px; color: var(--text-muted); }
    .graph-stage { position: relative; background: var(--bg-content); }
    .graph-canvas {
        position: absolute !important; inset: 0 !important;
        width: 100% !important; height: 100% !important;
    }
    .graph-stats {
        position: absolute; top: 10px; right: 12px; z-index: 1; pointer-events: none;
        max-width: calc(100% - 24px); padding: 6px 10px;
        border-radius: var(--radius-md);
        background: var(--glass-bg);
        backdrop-filter: blur(16px) saturate(160%);
        -webkit-backdrop-filter: blur(16px) saturate(160%);
        border: 1px solid var(--glass-border);
        box-shadow: var(--shadow-card);
    }
    .graph-canvas-tools {
        position: absolute; bottom: 16px; right: 16px; z-index: 1; gap: 2px; padding: 4px;
        border: 1px solid var(--glass-border);
        border-radius: var(--radius-md);
        background: var(--glass-bg);
        backdrop-filter: blur(16px) saturate(160%);
        -webkit-backdrop-filter: blur(16px) saturate(160%);
        box-shadow: var(--shadow-popover);
    }
    .graph-drawer {
        flex-shrink: 0; border-top: 1px solid var(--border-color); background: var(--bg-panel);
        padding: 0 !important; gap: 0 !important;
    }
    .graph-drawer > .q-expansion-item__container > .q-item { min-height: 38px; padding: 7px 16px; color: var(--text-secondary); font-size: 13px; }
    .graph-drawer .q-item__section--avatar { min-width: 28px; }
    .graph-drawer .q-item .q-icon { font-size: 17px; }
    .graph-paper { max-width: 780px; margin: 0 auto; padding: 30px clamp(20px, 4cqw, 48px) 52px; gap: 26px; }
    .graph-detail { gap: 0; color: var(--text-primary); overflow-wrap: anywhere; }
    .graph-detail > *, .graph-detail .nicegui-row, .graph-detail .nicegui-column,
    .graph-detail .knowledge-evidence > * { min-width: 0; max-width: 100%; }
    .graph-detail .break-words { overflow-wrap: anywhere; }
    .graph-detail-meta { gap: 8px; margin-bottom: 16px; }
    .graph-detail .knowledge-metadata { color: var(--text-muted); border: 0; padding: 0; }
    .graph-kind-label { padding: 2px 9px; background: var(--bg-control); border-radius: 999px; font-size: 11.5px; font-weight: 500; color: var(--text-secondary); }
    .graph-detail-actions .q-btn { color: var(--text-muted); min-height: 30px; }
    .graph-detail-title { font-size: 25px; line-height: 1.4; font-weight: 600; letter-spacing: -0.025em; }
    .graph-aliases { margin-top: 8px; line-height: 1.6; }
    .graph-summary { margin-top: 16px; font-size: 15px; line-height: 1.85; white-space: pre-wrap; color: var(--text-secondary); }
    .graph-detail-primary { margin: 20px 0 26px; }
    .graph-detail-primary .q-btn { min-height: 33px; padding: 4px 12px; color: var(--text-secondary); }
    .graph-detail-primary .graph-primary-action { background: var(--bg-control); color: var(--text-primary); }
    .graph-section { border-top: 1px solid var(--border-color); padding: 0 !important; gap: 0; }
    .graph-relations > .q-expansion-item__container > .q-item { padding: 13px 0; min-height: 46px; font-size: 13px; font-weight: 500; }
    .graph-relations .q-item__section--avatar { min-width: 28px; color: var(--text-muted); }
    .graph-relations .q-item .q-icon { font-size: 17px; }
    .graph-relations .q-expansion-item__content { padding-bottom: 16px; }
    .graph-section-heading { padding: 16px 0 12px; font-size: 13px; font-weight: 500; }
    .graph-section-heading > .q-icon { color: var(--text-muted); }
    .graph-evidence-empty { width: 100%; padding: 16px; border-radius: var(--radius-md); background: var(--bg-panel); }
    .graph-detail .knowledge-evidence { margin-bottom: 12px; padding: 15px 16px; background: var(--bg-panel); line-height: 1.7; }
    .graph-relation-path { margin: 20px 0 16px; padding: 8px 10px; background: var(--bg-panel); border-radius: var(--radius-md); }
    .graph-relation-path ~ .theme-text-secondary { margin-bottom: 12px; }
    .graph-edge-row .q-btn__content { overflow-wrap: anywhere; }
    .graph-review { padding: 0 !important; border-top: 1px solid var(--border-color); color: var(--text-muted); }
    .graph-review > .q-expansion-item__container > .q-item { padding: 12px 0; min-height: 42px; font-size: 12px; }
    .graph-review .q-item__section--avatar { min-width: 28px; }
    .graph-review .q-icon { font-size: 17px; }
    .graph-review .q-expansion-item__content { padding: 4px 0 16px; }
    .graph-empty { padding: 48px 24px; gap: 10px; text-align: center; color: var(--text-muted); }
    .graph-empty-icon { font-size: 32px; margin-bottom: 4px; opacity: 0.72; }
    .graph-empty-title { font-size: 15.5px; font-weight: 500; color: var(--text-secondary); }
    .graph-empty-hint { max-width: 360px; font-size: 13px; line-height: 1.8; }
    .graph-empty .q-btn { margin-top: 8px; color: var(--text-secondary); }
    @container (max-width: 540px) {
        .graph-header { height: auto; min-height: var(--toolbar-height); flex-wrap: wrap; padding-top: 6px; padding-bottom: 6px; }
        .graph-space-picker { flex: 1 1 120px; }
        .graph-filters { order: 3; flex-basis: 100%; }
        .graph-paper { padding: 24px 20px 40px; }
        .graph-detail-title { font-size: 22px; }
    }
    .graph-references {
        flex-shrink: 0; border-top: 1px solid var(--border-color); background: var(--bg-panel);
    }

    /* 设置辅助样式 */
    .settings-search { margin: 10px 10px 4px; width: calc(100% - 20px); }
    .settings-search-result { min-height: 52px; padding: 8px 10px; text-align: left; border-radius: var(--control-radius); }
    .settings-search-result .q-btn__content { justify-content: flex-start; }
    .settings-search-result .q-btn__content > div { white-space: normal; }
    .setting-change-actions { min-height: 24px; }
    .setting-change-actions .q-btn { min-height: 24px; padding: 2px 5px; }
    .settings-location-note { padding: 10px 20px; border-bottom: 1px solid var(--border-color); background: var(--bg-content); }
    .settings-test-context { overflow-wrap: anywhere; }
    .settings-service > .q-expansion-item__container > .q-item {
        padding: 11px 8px;
        align-items: center;
        gap: 10px;
    }
    .settings-service-summary { overflow-wrap: anywhere; }
    .settings-service-status {
        flex-shrink: 0;
        align-self: center;
        line-height: 1.2;
        padding: 2px 8px;
        border-radius: 999px;
        background: var(--bg-control);
    }
    .settings-service .settings-field-actions {
        padding-left: calc(var(--settings-label-width) + 24px);
        margin-top: 2px;
        margin-bottom: 4px;
    }
    .settings-service .setting-row { border-bottom: 0; padding: 10px 0; }
    .settings-disabled-note { padding: 8px 0; }
    .settings-changes-dialog { max-height: 80vh; overflow: auto; }
    .settings-change-row { padding: 10px 0; border-bottom: 1px solid var(--border-color); }
    .settings-change-value { white-space: pre-wrap; overflow-wrap: anywhere; user-select: text; }

    /* 工具辅助样式 */
    .recall-result { border: 1px solid transparent; border-radius: var(--radius-md); }
    .recall-result-selected { border-color: var(--text-accent); }
    .tool-steps { border-bottom: 1px solid var(--border-color); padding-bottom: 12px; gap: 8px 20px; }
    .sync-failure-summary { border-bottom: 1px solid var(--border-color); max-height: 35vh; overflow-y: auto; }
    .log-row-copy { opacity: .5; }
    .log-row-copy:hover, .log-row-copy:focus-visible { opacity: 1; }
    @media (prefers-reduced-motion: no-preference) { .log-row-copy { transition: opacity .12s ease; } }

    /* 降心智交互：前置就绪条、引导清单、大纲目录、弱化选填项 */
    .library-readiness-banner {
        background: var(--bg-control);
        border-bottom: 1px solid var(--border-color);
    }
    .reader-return-btn {
        font-size: 12px;
        padding: 2px 8px;
        border-radius: var(--radius-sm);
    }
    .reader-ref-badge {
        font-size: 12px;
        padding: 2px 8px;
        border-radius: var(--radius-sm);
    }
    .reader-outline-menu {
        max-height: 60vh;
        min-width: 220px;
        max-width: 340px;
    }
    .reader-outline-item {
        min-height: 30px;
        padding-top: 4px;
        padding-bottom: 4px;
    }
    .onboarding-host {
        min-height: 100%;
        justify-content: center;
    }
    .onboarding-panel {
        max-width: 540px;
        padding: 24px;
        border-radius: var(--radius-lg);
        border: 1px solid var(--border-color);
        background: var(--bg-panel);
    }
    .onboarding-step {
        padding: 12px 14px;
        border-radius: var(--radius-md);
        border: 1px solid var(--border-color);
        background: var(--bg-surface);
    }
    .onboarding-step-done {
        color: #16a34a;
    }
    .body--dark .onboarding-step-done {
        color: #4ade80;
    }
    .onboarding-primary-btn {
        background: var(--text-accent) !important;
        color: #fff !important;
        border-radius: var(--radius-sm);
        padding: 2px 10px;
    }
    .onboarding-action-btn {
        border-radius: var(--radius-sm);
        color: var(--text-primary);
    }
    .editor-optional-field {
        opacity: 0.78;
    }
    .editor-optional-field:focus-within {
        opacity: 1;
    }
    .mcp-status-banner {
        background: var(--bg-control);
        border: 1px solid var(--border-color);
    }
    .recall-filters-expansion {
        border: 1px solid var(--border-color);
        border-radius: var(--radius-sm);
        background: var(--bg-surface);
    }
    .recall-filters-expansion .q-item {
        min-height: 32px;
        padding: 4px 10px;
        font-size: 12px;
        color: var(--text-secondary);
    }
</style>
'''


def inject_theme_css():
    """注入主题 CSS 到页面"""
    ui.add_head_html(THEME_CSS)


def init_theme(dark_mode, theme: str):
    """
    初始化主题

    Args:
        dark_mode: NiceGUI dark_mode 对象
        theme: 主题名称 ('light', 'dark', 'pink')
    """
    # 在页面初始化时注册主题控制元素，不能等进入可刷新的设置页后才创建。
    # 共用切换入口，body 的主题 class 也会随首帧下发。
    apply_theme(dark_mode, theme)


def apply_theme(dark_mode, theme: str):
    """
    切换主题

    Args:
        dark_mode: NiceGUI dark_mode 对象
        theme: 主题名称 ('light', 'dark', 'pink')
    """
    ui.query("body").classes(remove="theme-pink")

    if theme == "dark":
        dark_mode.enable()
        ui.colors(primary=DARK_PRIMARY)
    elif theme == "pink":
        dark_mode.disable()
        ui.query("body").classes("theme-pink")
        ui.colors(primary=PINK_PRIMARY)
    else:  # light
        dark_mode.disable()
        ui.colors(primary=LIGHT_PRIMARY)

    try:
        ui.run_javascript(
            f"window.pywebview?.api?.set_theme_mode?.({'true' if theme == 'dark' else 'false'});"
        )
    except Exception:
        pass
