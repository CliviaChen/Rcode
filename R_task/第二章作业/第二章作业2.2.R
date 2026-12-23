setwd("E:/R/Rcode/R_task/第二章作业")#定位工作文件夹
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