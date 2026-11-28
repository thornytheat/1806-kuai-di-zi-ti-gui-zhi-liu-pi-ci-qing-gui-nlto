# 快递自提柜滞留批次清柜

按晚峰入柜压力安排清柜，格口占用与预计释放件数分别对账。 工作台面向末端站点调度员，处理清柜任务单和分派定时清柜。

```sh
docker compose up --build -d
docker compose exec -T app pytest -q
```

工作台 `http://localhost:18205`。按分区筛选，点选记录可展开四项实测、修订链和模型的局部响应。重算容量后导出对账 CSV，签发回执留存在本地数据卷。接口说明位于 `/docs`。

```sh
docker compose exec -T app python -m parceljanitor.cli evidence
docker compose exec -T app python -m parceljanitor.cli compare --capacity 0
docker compose down
```

[使用手册](docs/OPERATIONS.md) · [字段和算法](docs/SPEC.md) · [模块和陷阱](docs/DEPTH.md)
