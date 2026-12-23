setwd("C:/Users/Clover/Desktop/Rcode/Chapter 2")

##### 1.选取子集 #####
xx <- data.frame(state.x77[,c("Murder","Population","Income")])

xx1 <- xx[xx$Income >= 5000 & xx$Income < 6000, ]
View(xx1)

xx2 <- xx[which(xx$Income >= 5000 & xx$Income < 6000), ]
View(xx2)

xx3 <- subset(xx, Income >= 5000 & Income < 6000)
View(xx3)


##### 2.数据合并 #####
library(pedquant)

# 2.1 列合并
stock1 <- md_stock(c("000001.SS","000002.SS"), from="2022-02-01", to="2022-02-20", sleeping=1)
stock1.1 <- cbind(stock1[[1]], stock1[[2]])
View(stock1.1)

stock2 <- md_stock('000005.SS', from="2022-02-01", to="2022-02-10", sleeping=1) 
stock2.1 <- cbind(stock1[[2]], stock2[[1]])
View(stock2.1)


# 2.2 行合并
stock3 <- md_stock('000005.SS', from="2022-02-11", to="2022-02-20", sleeping=1)
stock3.1 <- rbind(stock2[[1]], stock3[[1]])
View(stock3.1)


# 2.3 merge函数
score.m <- data.frame(学号=c(1,3,5,6,7,9,10),高数成绩=c(70,76,82,56,90,92,67))
score.e <- data.frame(学号=c(1,2,3,4,7,8,10),英语成绩=c(50,82,78,45,89,93,70))

merge(score.m,score.e)  # 合并数据框

merge(score.m, score.e, all=T) #合并数据框，输出所有的行
merge(score.m, score.e, all.x=T) #合并数据框，包含第一个数据框的所有行
merge(score.m, score.e, all.y=T) #合并数据框，包含第二个数据框的所有行


score.m2 <- data.frame(学号=c(1,3,5,6,7,9,10),
                     班级=c(rep("金融1201",2),rep("金融1202",2),"金融1203","金融1204","金融12实"),
                     高数成绩=c(70,76,82,56,90,92,67))
score.e2 <- data.frame(学号=c(1,2,3,4,7,8,10),
                     班级=c("金融1201","金融1202","金融1203","金融1204","金融12实",rep("创金12",2)),
                     英语成绩=c(50,82,78,45,89,93,70))

merge(score.m2, score.e2, all=T) #列名相同的合并，一个列名只有一列
merge(score.m2, score.e2, by="学号", all=T)  #按照学号合并
merge(score.m2, score.e2, by=c("学号","班级"), all=T) #按照学号合并



##### 3.长宽格式的转换 #####
# 3.1 stack()和unstack()
xx01 <- data.frame(age=c(20,21,20,22,19), per=c(60,50,70,80,90))
xx01

xx02 <- stack(xx01) # 转换成长数据框
xx02

xx03 <- data.frame(stunames=c("王一","张二","陈三","李四","孙六"), age=c(20,21,20,22,19), per=c(60,50,70,80,90))
xx03

xx04 <- stack(xx03, select=-stunames) # 转换成长数据框，忽略stunames变量
xx04

xx05 <- unstack(xx04)  #将长数据转换成宽数据
xx05


# 3.2 melt()函数
xx10 <- data.frame(stunames=c("王一","张二","陈三","李四","孙六"),age=c(20,21,20,22,19),per=c(60,50,70,80,90))
xx10

install.packages("reshape")
library(reshape)

xx101 <- melt(xx10,id.vars="stunames")  # 将宽数据转换成长数据
xx101


###将数组转换成数据框
xx102 <- array(1:3, dim=c(2,2,2))
xx102

xx103 <- melt(xx102,varnames=LETTERS[24:26],value.name="Val")
xx103


###还原
xx104 <- melt(xx10,id.vars="stunames")
xx104

xx105 <- cast(xx104) #还原数据框
xx105

xx106 <- cast(xx104, formula = stunames~variable, subset=(variable=="age")) #还原后只取age列
xx106


# 3.3 reshape()函数
install("RODBC")
library("RODBC")

a <- read.csv("data/stock_sample.csv", stringsAsFactors=F)
a1 <- reshape(a, timevar = "Date", idvar = "Code", direction = "wide")
View(a1)

a2 <- reshape(a, timevar = "Code", idvar = "Date", direction = "wide")
View(a2)


state.x77 <- as.data.frame(state.x77)
View(state.x77)
xx <- reshape(state.x77, idvar = "state", ids = row.names(state.x77),
                  times = names(state.x77), timevar = "Characteristic",
                  varying = list(names(state.x77)), direction = "long")
View(xx)


