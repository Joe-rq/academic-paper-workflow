# standards/ — 命名规则与标准

假设、研究记录、论文的编号和目录名由脚本分配与校验；调研笔记、经验、过程文件的命名没有脚本检查，靠自觉。手写路径时照这张表来。

| 对象 | 规则 | 例子 |
|---|---|---|
| 假设目录 | `research/hNNN-<slug>/`。编号 h001 起，三位数字，顺序使用、不复用，证伪的也保留 | `research/h001-calibration/` |
| 研究记录 | `research/hNNN-<slug>/studies/sNNN-<slug>/record.md`。编号 s001 起，全项目连续，不按假设重新计数 | `research/h001-calibration/studies/s001-pilot/record.md` |
| 论文目录 | `papers/<slug>/` | `papers/calibration-gain/` |
| slug | 小写字母、数字、连字符；以字母或数字开头；1 到 64 个字符 | `calibration-gain` |
| 调研笔记、经验 | `YYYYMMDD-主题.md`，日期用创建当天 | `20261130-校准文献.md` |
| 过程文件 | `_scratch/`，不入库 | `_scratch/plot.png` |

- 编号按“现有最大编号加一”分配：最大编号的目录被删，这个编号会被再次分出去。所以不删假设目录和研究记录目录。
- 中文陈述和标题生成不出合法 slug，脚本会直接报错。建假设、建论文时另给一个英文 `--slug`。
- 主题用看得懂的短语，不用“笔记 1”这类过一阵就不知道是什么的名字。

## 标准

| 文件 | 内容 |
|---|---|
| `study-record.md` | 研究记录必须有哪些字段；六种研究类型（实验 `experiment`、语料 `corpus`、田野 `fieldwork`、档案 `archive`、形式化 `formal`、仿真 `simulation`）各加什么 |
