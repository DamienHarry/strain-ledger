# Strain Ledger · 应变查验台

[English](README.md) · [十条读数示例](examples/branches.csv) · [在 YieldTrace 查看三条路径](https://damienharry.github.io/DamienHarry/demos/yieldtrace/#branches-zh) · [算法](docs/order.md)

**应变回退了 11 次，为什么有 16 条读数无法同时纳入？** 取自同一个试样的 614 条测量记录中，相邻两次采样出现了 11 次回退。保持原始采集顺序，要求应变严格递增，最多只能选出 598 条。一次回退就可能影响后面好几条读数。

本工具支持多个试样交错记录的 CSV，标出相邻异常，计算每条读数能否进入最长序列。它保留原行号和试样内的采样编号，原文件保持不变。请结合仪器和加载过程判断哪些数据有物理意义。

## 先核对一行

Python 3.9 或更高版本，只用标准库。命令在项目目录下运行。

```sh
python strain_ledger.py examples/branches.csv --format review --focus-line 8
```

示例有 10 条读数，每条最长路径含 8 条读数。前四条和最后两条固定。中间两条有三种组合。

| 中间两行 | 可以看出什么 |
| --- | --- |
| 6 → 8 | 第 6 和 9 行应变相同，无法同时选择。 |
| 7 → 8 | 第 7 和 8 行可以同时选择。 |
| 7 → 9 | 这是唯一不含第 8 行的最长路径。 |

`focus.longest_through` 为 `"2"`，说明三条路径中有两条含第 8 行。`witness_if_required` 给出一组达到最大长度的原行号。因为原始文件存在两次回退，命令返回 1，仍会打印结果。退出码 2 表示无法完成检查。

## 选择用途

- **找出采样异常**。默认模式显示每个试样的异常次数和原文件摘要，列出重复或下降的首批相邻读数。`binary64` 还会提示转成双精度后相邻应变是否重合、溢出或过小。
- **比较最长路径**。`--format review` 把读数分为所有路径都有、部分路径有、没有路径包含三类。指定 `--focus-line` 可分别查看必须包含该行和禁止包含该行时的最大长度。`--limit 0` 可关闭各类示例。报告省去读数和试样名，原行号和数量仍有可能透露实验信息。
- **比较不同假设**。`--format order-case` 生成供 [YieldTrace](https://github.com/DamienHarry/yieldtrace) 复核的 JSON，含全部原始读数。退出码 0 表示导出成功，采样顺序仍可能有问题。
- **交给严格拟合程序**。`--format yieldtrace` 输出 CSV。若应变重复或回退、少于三个读数，或双精度转换存在上述问题，就拒绝整次交接。

```sh
python strain_ledger.py examples/synthetic.csv --group-column specimen
python strain_ledger.py examples/branches.csv --format order-case > strain-order.json
python strain_ledger.py examples/two-runs.csv --group-column specimen --only R --format yieldtrace > selected.csv
```

请写到新文件，并妥善保管。Windows 下可以在命令提示符或 PowerShell 7.4 及以上版本运行重定向。将 `strain-order.json` 导入[单文件页面](https://damienharry.github.io/DamienHarry/demos/yieldtrace/#branches-zh)复核第 8 行。含该行时为 335.14 或 336.84 MPa，不含时为 315.94 MPa。结果来自合成示例，只用于说明顺序对分析的影响。

输入为 UTF-8 CSV，默认列名 `strain,stress_mpa`。用于 YieldTrace 时，应变使用工程应变小数，应力单位为 MPa，程序不会换算。分组检查使用 `--group-column`，三个单试样模式还需用 `--only` 指定一个试样。原始文件上限 32 MiB、50 万条记录，最多选取 2,000 个试样。路径复核每次最多 5 万条读数。[交接文件限制](docs/order.md#passing-measurements-onward)。

## 用公开记录复现

从 [加州大学伯克利分校课程数据页](https://stat151a.berkeley.edu/spring-2024/datasets/data.html#aluminum-dataset)的 Aluminum Dataset 部分下载教学汇总 CSV。脚本会核对教学文件的 SHA-256。仓库不附带实测数据。

```sh
python check_berkeley.py aluminum_dataset.csv --compare
```

脚本按试样分组，对 154 组记录逐对比较，独立校验最长路径长度和条数。仅考虑 `T_` 开头的 100 组共 65,670 条应变读数，有 72 组出现重复或回退，28 组的相邻异常次数与每条最长路径之外的读数数量不同，41 组存在多条最长路径。

上述统计仅看应变。导出时还会检查应力。全部 154 组中，153 组共 127,335 条读数可形成完整复核文件。第 66575–66578 行的应力是 `NA`，因此所属试样的全部 439 条记录都不导出。本例没有计算实测材料性能。

原始数据来自 [Michael Shields，Mendeley Data v2](https://doi.org/10.17632/rd6jm9tyb6.2)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 授权。[英文版复现说明](README.md#reproduce-a-measured-example-without-bundling-the-data)列出了校验步骤。

试样编号和试验条件见 [B. S. Aakash、JohnPatrick Connors 和 Michael D. Shields 的论文](https://doi.org/10.1016/j.dib.2019.104085)，也可直接阅读 [PubMed Central 开放全文](https://pmc.ncbi.nlm.nih.gov/articles/PMC6603851/)。

[代码采用 MIT 许可](LICENSE)
