# Schema fixture matrix

`unit/test_schema_fixture_matrix.py` 以代码生成每种主实体的 3 个正向样例和 8 个故意损坏样例。这样 UUID 与时间戳保持合法且不固化真实个人数据；失败维度覆盖必填字段、额外字段、ID、版本、类型与日期格式。数值状态的条件样例另见 `unit/test_schema_validation.py`。
