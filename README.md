# BuilderMaster 建筑导入工具（Windows exe）

单文件桌面工具：选建筑文件 → 解析预览 → 一键写进存档的 `resources/BuilderMaster/build`，游戏里打开 BuilderMaster 点导入就行。省掉手动挪文件那一步。

纯本地运行：不联网、不需要登录、不收集任何信息。

## 下载

到 [Releases](https://github.com/WuXiaoHax114514/bm-importer/releases/latest) 下 `BuilderMasterImporter.exe`，双击。

## 支持格式

| 格式 | 来源 |
| --- | --- |
| `.schem` | WorldEdit / FAWE（Sponge v1/v2，含方块状态） |
| `.mcstructure` | 基岩版原生结构 |
| `.litematic` | Java 版 Litematica（多区域合并） |
| `.schematic` | 老版 MCEdit / WorldEdit（数字 ID → 现代 ID） |
| `.json` | BuilderMaster 蓝图 / palette+blocks |

输出为 BuilderMaster 自带 DBBuild 格式；空气会被丢弃，认不出的方块会单独计数提示。

## 用法

1. 点“自动查找”或“浏览”，选存档根目录（里面应有 `resources` 文件夹，程序会记住）
2. 选建筑文件，右侧看到尺寸、方块数、等轴测预览
3. 改名字 → 点“写进存档 build”
4. 游戏里：BuilderMaster 面板 → 导入 → 选这个名字

## 命令行（可选）

```
BuilderMasterImporter.exe --cli house.schem --save "D:\...\我的存档" --name 小屋
```

## 关于 proloader

云端取建筑的思路参考了 [proloader](https://github.com/adfawrgvaegw/proloader)（AGPL-3.0），但**没有使用其源码**，也没有复刻它的手机号登录与租赁服协议发包：那套依赖网易租赁服私有协议，既不稳定也违反服务条款。本工具只做本地文件解析与落盘。

## 自己打包

```
pip install pyinstaller
pyinstaller --onefile --windowed --name BuilderMasterImporter app.py core.py
```

仓库自带 GitHub Actions（`.github/workflows/build-windows.yml`），推 tag `v*` 会自动出 exe 并发 Release。
