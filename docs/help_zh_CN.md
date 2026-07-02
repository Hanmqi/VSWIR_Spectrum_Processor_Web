# VSWIR Spectrum Processor Enhanced 帮助文档（中文）

适用版本：当前源码版  
界面语言：英文  
项目目录：`D:\Projects\VSWIR_Spectrum_Processor_Enhanced`

## 1. 软件用途

VSWIR Spectrum Processor Enhanced 是一个用于可见光-短波红外（VSWIR）光谱数据处理的桌面软件。它可以完成光谱导入、样品筛选、光谱预处理、质量控制、吸收峰提取、PCA 分析、结果导出和 HTML 报告生成。

典型使用场景包括：

- 批量查看 ASD、TXT、CSV、Excel 光谱数据。
- 对不同样品或样品组进行筛选、着色和比较。
- 对光谱进行断点校正、平滑、归一化、散射校正、吸光度转换、连续统去除和导数处理。
- 提取一个或多个吸收峰的位置、反射率、吸收深度、半峰宽和对称性。
- 运行 PCA，查看样品在主成分空间中的分布。
- 将图像、数据表、配置和报告导出给后续分析或论文制图使用。

## 2. 启动软件

第一次使用前，在项目目录中安装依赖：

```powershell
cd /d D:\Projects\VSWIR_Spectrum_Processor_Enhanced
py -m pip install -r requirements.txt
```

启动方式有两种：

```powershell
cd /d D:\Projects\VSWIR_Spectrum_Processor_Enhanced
py src\main_window.py
```

或双击项目目录中的 `run.bat`。

## 3. 界面结构

软件采用左侧绘图与结果表、右侧操作面板的布局。

- 菜单栏：`File`、`Edit`、`View`、`Workflow`。
- 主图区域：显示原始光谱、当前光谱、峰位置或 PCA 图。
- 结果表：显示 QC、峰提取、PCA 等分析结果。
- 右侧步骤页：`1 Data`、`2 Preprocess`、`3 Analyze`、`4 Output`。
- 状态提示：右下角显示当前操作状态或错误提示。

右侧步骤页是主要操作入口，建议按顺序使用：先导入数据，再预处理，然后分析，最后导出。

## 4. 数据格式

### 4.1 CSV / Excel

推荐格式是“样品为行、波长为列”。第一列用于样品名称，后续列名必须是数值型波长。

```text
sample,350,351,352,353
sample_1,0.123,0.124,0.126,0.127
sample_2,0.118,0.120,0.121,0.123
```

注意：

- 波长列名必须可以转换为数字。
- 同一个文件中不要出现重复样品名。
- 光谱数值中不要有空值或文本。
- CSV 或 Excel 每次选择一个文件即可。

### 4.2 TXT

TXT 模式支持选择一个或多个 `.txt` 文件。每个文件会被当作一个样品，样品名来自文件名。

软件会逐行读取每行最后一个可转换为数字的值。若文件中包含 ViewSpecPro 常见的额外头部数值，软件会保留最后 2151 个波段，并默认波长从 350 nm 开始。

### 4.3 ASD

ASD 模式支持选择一个或多个 `.asd` 文件。该功能依赖 `specdal` 包，已写入 `requirements.txt`。

### 4.4 元数据文件

元数据用于给样品分组。CSV 或 Excel 均可，必须至少包含以下两列：

```text
sample,group
sample_1,Group A
sample_2,Group B
```

`sample` 必须与光谱样品名完全一致。加载后，软件会按 `group` 给曲线着色。

## 5. 推荐工作流

1. 在 `1 Data` 中点击 `Load Spectra` 导入光谱。
2. 根据需要加载元数据，或手动给选中的样品分组。
3. 使用搜索框、复选框、`Select All`、`Clear Selection` 选择要显示或分析的样品。
4. 点击 `Run QC` 检查数据质量。
5. 在 `2 Preprocess` 设置参数并执行预处理。
6. 在 `3 Analyze` 输入峰位置和搜索范围，运行峰提取或 PCA。
7. 在 `4 Output` 导出光谱、结果、图像或 HTML 报告。
8. 对常用参数可使用 `Save Config` 保存，下次用 `Load Config` 恢复。

## 6. Data 页

`Data` 页用于导入、筛选和分组样品。

- `Load Spectra`：导入光谱文件。
- `Original Spectra`：显示导入时的原始光谱。
- `Current Spectra`：显示当前预处理后的光谱。
- `Search Samples`：按样品名过滤样品列表。
- `Select All`：选择当前列表中的所有样品。
- `Clear Selection`：清空当前选择。
- 样品列表复选框：决定哪些样品显示在图中，并影响后续分析和导出。
- `Group A` 输入框与 `Assign Group`：给选中样品分组。
- `Load Metadata`：从 CSV 或 Excel 导入样品分组。
- `Run QC`：运行质量控制并在结果表中显示状态。

如果图中曲线太多，建议先用搜索框或复选框只显示需要比较的样品。

## 7. Preprocess 页

`Preprocess` 页提供可配置的预处理功能。会修改 `Current Spectra` 的操作支持 `Undo`、`Redo` 和 `Reset`。

### 7.1 Range

- `Plot Min` / `Plot Max`：设置绘图显示的波长范围。
- `Crop Min` / `Crop Max`：裁剪实际光谱数据的波长范围。
- `Resample Start` / `Resample End` / `Resample Step`：重新采样到固定波长间隔。
- `Crop`：按裁剪范围更新 `Current Spectra`。
- `Resample`：按重新采样参数更新 `Current Spectra`。

### 7.2 Correction and Smoothing

- `Breakpoints`：断点校正波长，例如 `1000, 1800`。
- `Correct`：执行断点校正，常用于拼接传感器波段处的跳变修正。
- `SG Window`：Savitzky-Golay 平滑窗口长度，必须为奇数。
- `SG Polynomial`：Savitzky-Golay 多项式阶数，必须小于窗口长度。
- `Savitzky-Golay`：执行 SG 平滑。
- `Moving Avg Window`：移动平均窗口大小。
- `Moving Average`：执行移动平均平滑。
- `Continuum`：生成并显示连续统去除光谱；该操作不会替换 `Current Spectra`，但会供 `Find CR Peaks` 使用。

### 7.3 Transform

- `Normalize`：选择归一化方式。
  - `minmax`：每条光谱缩放到 0-1。
  - `max`：按最大绝对值缩放。
  - `area`：按光谱面积或总和缩放。
- `SNV`：标准正态变量变换，用于减少散射差异。
- `MSC`：多元散射校正，以平均光谱作为默认参考。
- `Absorbance Base`：吸光度转换的对数底数，可选 `10`、`2`、`e`。
- `Absorbance`：将反射率转换为吸光度。
- `1st Derivative` / `2nd Derivative`：显示一阶或二阶导数光谱；导数图不会替换 `Current Spectra`。

### 7.4 History

- `Undo`：撤回上一个会修改 `Current Spectra` 的预处理操作。
- `Redo`：恢复刚撤回的预处理操作。
- `Reset`：回到导入时的原始光谱。

重新加载光谱后，撤回历史会被清空。

## 8. Analyze 页

`Analyze` 页用于峰提取和 PCA。

### 8.1 Peak Analysis

- `Peak Positions`：输入一个或多个目标峰位，例如 `1400,1900,2200`。
- `Search Ranges`：输入搜索范围，例如 `1350-1450,1850-1950,2150-2250`。
- `Shoulder Threshold`：连续统去除峰的肩部检查阈值。
- `Find Raw Peaks`：在当前光谱中寻找局部最低反射率，并输出峰位和峰反射率。
- `Find CR Peaks`：在连续统去除光谱中寻找吸收峰，并输出吸收深度、半峰宽、对称性等指标。

输入规则：

- 多个峰位用逗号或分号分隔。
- 如果只输入一个搜索范围，它会应用到所有峰位。
- 如果输入多个搜索范围，数量必须与峰位数量一致。
- 如果不输入搜索范围，默认使用目标峰位前后 100 nm。

### 8.2 PCA

- `Components`：选择主成分数量。
- `Center`：是否对各波段进行均值中心化。
- `Scale`：是否按标准差缩放各波段。
- `Run PCA`：计算 PCA 并绘制 PC1-PC2 得分图。

PCA 结果包括：

- Scores：每个样品的主成分得分。
- Loadings：每个波长在主成分上的载荷。
- Variance：每个主成分解释的方差比例。

## 9. Output 页

`Output` 页用于批处理、配置和导出。

- `Run Batch`：执行默认批处理流程：断点校正、SG 平滑、连续统去除、QC 和 CR 峰提取。
- `Run QC`：单独运行质量控制。
- `Save Config`：保存当前参数为 JSON。
- `Load Config`：加载之前保存的 JSON 参数。
- `Export Spectra`：导出当前光谱数据。
- `Export Results`：导出结果表；Excel 格式会尽量包含 Peak、QC、PCA Scores、PCA Loadings、PCA Variance 等工作表。
- `Export Figure`：导出当前图像，可用于报告或论文制图。
- `Export Report`：导出 HTML 报告，包含参数、QC、峰结果和图像。

## 10. 浅色/深色主题

菜单路径：

```text
View > Theme > Light
View > Theme > Dark
```

浅色主题适合日常数据处理和截图；深色主题适合长时间查看或低光环境。

## 11. 常见问题

### 导入后没有曲线

请检查：

- 文件格式是否为 `.asd`、`.txt`、`.csv`、`.xlsx` 或 `.xls`。
- CSV/Excel 的波长列名是否为数字。
- 是否选择了样品复选框。
- 光谱表中是否有空值或文本。

### 为什么只能选择一种文件格式？

同一次导入需要使用相同格式。请不要同时选择 `.asd` 和 `.txt`，也不要同时选择多个 CSV/Excel 文件。

### 为什么 Savitzky-Golay 报错？

常见原因：

- `SG Window` 不是奇数。
- `SG Window` 小于或等于 `SG Polynomial`。
- `SG Window` 大于光谱波段数量。

### 为什么连续统去除峰显示 shoulders not near continuum？

这表示搜索范围两端可能没有接近连续统水平。可以尝试扩大或调整 `Search Ranges`，让吸收峰左右两侧都包含足够的肩部区域。

### 预处理可以撤回吗？

可以。`Crop`、`Resample`、`Correct`、`Savitzky-Golay`、`Moving Average`、`Normalize`、`SNV`、`MSC`、`Absorbance` 等会修改 `Current Spectra` 的操作可以用 `Undo` 撤回。`Continuum` 和导数按钮主要用于显示派生结果，不替换 `Current Spectra`。

### 如何让图里只显示部分光谱？

在 `Data` 页取消不需要的样品复选框，或使用搜索框过滤样品后再选择。后续峰提取和导出也会优先使用当前选择的样品。

## 12. 使用建议

- 保留一份原始数据，不要直接覆盖。
- 建议先做 QC，再进行批处理和峰提取。
- 峰提取前先用图像确认目标峰附近是否存在明显吸收特征。
- 连续统去除峰分析时，搜索范围应覆盖完整吸收峰及左右肩部。
- 常用参数请用 `Save Config` 保存，保证不同批次数据可复现。
- 论文或报告中使用的图像建议同时保存对应的配置和导出结果表。
