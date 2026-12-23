setwd("E:/R/Rcode/R_task/第二章作业")#定位工作文件夹
init_data <- read_excel("E:/R/Rcode/R_task/第二章作业/data/FS_Combas.xlsx", 
                        col_names = c('Stkcd', 'ShortName', 'Accper', 'Typrep', 'TotalAsset', 'Leverage'),
                        skip = 3,
                        col_types = c('text', 'text', 'text', 'text', 'numeric', 'numeric')
                        )

#判断是否有缺失值
is.na(init_data)
#剔除缺失值
init_data1 <- na.omit(init_data)

#计算企业资产负债率

init_data1$LevRatio <- init_data1$Leverage / init_data1$TotalAsset
# transform 版本 init_data1 <- transform(init_data1, LevRatio = TotalAsset/Leverage)

#定义新变量，分段赋值虚拟变量
init_data1$LevLevel <- NA
init_data1$LevLevel[init_data1$LevRatio < 0.2] <- 1
init_data1$LevLevel[init_data1$LevRatio >= 0.2 & init_data1$LevRatio < 0.5] <- 2
init_data1$LevLevel[init_data1$LevRatio >= 0.5 & init_data1$LevRatio < 0.8] <- 3
init_data1$LevLevel[init_data1$LevRatio >= 0.8 & init_data1$LevRatio < 1] <- 4
init_data1$LevLevel[init_data1$LevRatio >= 1] <- 5

#开始数据合并
library(lubridate)
init_data1$Accper <- ymd(init_data1$Accper)
init_data2 <- init_data1[init_data1$Typrep == 'A'&
                           month(init_data1$Accper) == 12&
                           day(init_data1$Accper) == 31,] 
#保存为R格式文件
save(init_data2, file = "上市公司总资产和负债.Rdata")