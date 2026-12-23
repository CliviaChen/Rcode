# iFinDR 1.1（官方 Windows SDK 提取）

- 官方下载入口：https://download.10jqka.com.cn/index/download/id/356/
- 官方 SDK：`THSDataInterface_Windows_20261201.zip`
- SDK 中 x64 与 x86 自带的 `iFinDR_1.1.tar.gz` 完全相同。
- R 包 SHA-256：`d15cec15ec7b227e40832ed1aa9f4b6e703c5260783cc3b28819302f0171eec5`
- 压缩包：`iFinDR_1.1.tar.gz`（6,026,318 字节）
- 已安装到项目内 R 库：`library/`

## 在 R 中加载

```r
.libPaths(c("E:/R/Rcode/iFinDR_1.1/library", .libPaths()))
library(iFinDR)
packageVersion("iFinDR")  # 1.1
```

## SuperCommand 登录尝试

直接启动官方 `bin\Tool\SuperCommand.exe` 后，登录窗口已自动填入账号和保存的密码。
点击“登录”后官方程序返回：

> 登录失败! 错误代码：-1
> 原因：没有使用权限

因此未获得 `refresh_token`，并按用户要求停止，没有继续申请权限或测试 token 换取流程。
见同目录截图 `SuperCommand_登录失败_无使用权限.png`。
