# 安全策略

## 绝不入库

- Kaggle API 凭据（`kaggle.json`、`KAGGLE_KEY`、`KAGGLE_USERNAME`）
- SSH 私钥/公钥、服务器地址、端口、登录方式
- 任何第三方 token、cookie、密码

CI 的 `secrets-scan` job 会拒绝包含常见凭据模式的文件。**发现误报请联系维护者，不要删除检查。**

## 服务器与运行环境

- 服务器访问凭据只存在于维护者本地，不写入本仓库、不写入 issue/PR
- 自托管 runner 的注册 token 视为一次性凭据，使用后立即撤销
- 提交 Kaggle 只能通过 `best/submission_best.csv` + 人工批准，不允许 CI 自动提交

## 数据

- 比赛数据（`data/puzzles.csv`）不随仓库分发，由每位成员自行下载
- 不得在仓库、issue、PR 中粘贴完整数据集内容

## 汇报

发现安全问题时不要开公开 issue，直接私下联系维护者。
