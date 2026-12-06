# medical-portal

医院患者门户与随访检索后端服务。

## 目录结构

- `src/routes/staff_search.py`：门诊导医与随访坐席检索接口（`POST /api/v1/staff/patients/search`）
- `src/repositories/patient_export.py`：`patients` 表检索数据访问层
- `src/utils/report_filter.py`：院内离线统计报表使用的条件拼装工具
- `scripts/monthly_bi_report.py`：每月隔离统计机执行的临床汇总批处理脚本
- `tests/test_patient_export.py`：检索模块基础单测
