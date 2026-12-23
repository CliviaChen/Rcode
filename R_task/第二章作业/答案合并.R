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

library(readxl)
load("E:/R/Rcode/R_task/第二章作业/上市公司总资产和负债.Rdata")
industry_data <- read_excel("E:/R/Rcode/R_task/第二章作业/data/STK_LISTEDCOINFOANL.xlsx", 
                            col_names = c('Stkcd', 'ShortName', 'Accper', 'IndustryName', 'IndustryCode'),
                            skip = 3,
                            col_types = c('text', 'text', 'text', 'text', 'text')
)#两表的股票名称和日期格式名称保持一致
industry_data$Accper <- as.Date(industry_data$Accper)
#开始合并数据 merge(score.m2, score.e2, by="学号", all=T)
init_data3 <- merge(init_data2, industry_data,
                    by = c("Stkcd", "Accper"),
                    all.x = T)
#用产业代码来判断公司所处行业，开头为j即为金融服务业
init_data4 <- init_data3[!grepl('^j', init_data3$IndustryCode), ]

#计算各行业的平均资产负债率
library(reshape)
long_data <- melt(init_data4, 
                  id.vars = 'IndustryName', 
                  measure.vars = 'LevRatio',
)
industry_Lev <- cast(long_data, 
                     formula = IndustryName~variable, 
                     fun.aggregate = mean)
#保存文件
save(industry_Lev, file = "第二章作业2.2.Rdata")