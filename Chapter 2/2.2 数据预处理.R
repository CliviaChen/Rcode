setwd("C:/Users/Clover/Desktop/Rcode/Chapter 2")

##### 1.特殊数据处理 #####
# 1.1 缺失值
x <- c(1:5, NA)
is.na(x)            #识别缺失值
x[is.na(x)] <- 0.1  #缺失值赋值为0.1


library(WDI)
y <- WDI(country=c("AF","CN","US"), 
         indicator = "BN.CAB.XOKA.GD.ZS", 
         start = 2020, end = 2021)
y1 <- na.omit(y)     #删除缺失值

y.sum <- sum(y$BN.CAB.XOKA.GD.ZS)
y.sum <- sum(y$BN.CAB.XOKA.GD.ZS, na.rm=T)    #计算时删除缺失值


# 1.2 日期数据
#生成日期数据
as.Date("20-2026-9", format="%d-%Y-%m")
as.Date("10/01/20", "%m/%d/%y")

as.Date("01-Jan-2021", "%d-%b-%Y")
Sys.setlocale("LC_TIME","english")
as.Date("22日-2023年-02月",format="%d日-%Y年-%m月")

#生成时间序列数据
#向量
a = as.Date("2026-01-30")
b = as.Date("2026-03-10")
seq(from=a, to=b, by=1)

seq(from=a, by="month", length.out=5)

#二维时间表
t <- ts(1:12, frequency=4, start=2020)
t

#计算日期间隔
a <- ISOdate(2026,1,2)
b <- ISOdate(2026,2,6)
b-a
difftime(b,a,units="weeks")



##### 2.产生新变量 #####
library(WDI)
gdpcn <- WDI(country = "CN", indicator="NY.GDP.MKTP.CN",start=1980,end=2015)  #下载中国GDP数据
inv <- WDI(country = "CN", indicator="NE.GDI.FTOT.CN",start=1980,end=2015)    #下载中国投资数据

gdpcn$igdp <- inv$NE.GDI.FTOT.CN/gdpcn$NY.GDP.MKTP.CN
head(gdpcn,5)

gdpcn <- transform(gdpcn, igdp2 = inv$NE.GDI.FTOT.CN/NY.GDP.MKTP.CN)

gdpcn$igdp3 <- with(gdpcn,inv$NE.GDI.FTOT.CN/NY.GDP.MKTP.CN)



##### 3.修改变量名 #####
library(WDI)
dataset <- WDI(country="CN", indicator = c("NY.GDP.MKTP.CN","NE.GDI.FTOT.CN","PX.REX.REER"),start=1980,end=2015)

install.packages("reshape")
library(reshape)
dataset2 <- rename(dataset, c(iso2c="代码",country="国别",year="年份", NY.GDP.MKTP.CN="GDP",NE.GDI.FTOT.CN="投资",PX.REX.REER="实际有效汇率"))
head(dataset2,5)

names(dataset2)[5] <- c("I")

colnames(dataset) <- c("国别","代码1","代码2","年份","GDP","投资","实际有效汇率")
head(dataset,5)


##### 4.变量重新编码 #####
library(WDI)
xx <- WDI(country="all", indicator="NY.GDP.MKTP.CN",start=2020,end=2020)
xx <- na.omit(xx)

options(scipen = 100)
xx$GDP <- xx$NY.GDP.MKTP.CN/10^7

summary(xx$GDP)

#方法1
xx$收入水平 <- NA
xx$收入水平[xx$GDP >= 660000] <- "I" 
xx$收入水平[xx$GDP >= 55000 & xx$GDP < 660000 ] <- "II" 
xx$收入水平[xx$GDP >= 2900 & xx$GDP < 55000 ] <- "III" 
xx$收入水平[xx$GDP < 2900 ] <- "IV"
head(xx,5)

#方法2
xx <- within(xx, {
  收入水平1 <- NA
  收入水平1[GDP >= 660000] <- "I" 
  收入水平1[GDP >= 55000 & GDP < 660000 ] <- "II" 
  收入水平1[GDP >= 2900 & GDP < 55000 ] <- "III" 
  收入水平1[GDP < 2900 ] <- "IV"
})
head(xx,5)

#方法3
xx$收入水平2 <- cut(xx$GDP,c(0,2900,55000,660000,max(xx$GDP)+1), right = F)
levels(xx$收入水平2) <- c("IV","III","II","I")
head(xx,5)



##### 5.删除行列 #####
xx5 <- data.frame(state.x77[,c("Murder","Population","Income")])
head(xx5,5)

xx5 <- xx5[-2,]  #删除第二行
head(xx5,5)

xx5 <- xx5[,-2]  #删除第二列
xx5[,2] <- NULL
head(xx5,5)

xx5 <- data.frame(state.x77[,c("Murder","Population","Income")])
xx <- names(xx5) %in% "Income" ###"Income"是否在xx5中变量名中，返回为逻辑值
xx
xx5 <- xx5[!xx]
head(xx5,5)



##### 6.数据排序 #####
xx6 <- data.frame(state.x77[,c("Murder","Population","Income")])
head(xx6,5)

xx6 <- xx6[order(xx6[,3], decreasing=F),] #以第3列升序排序
xx6 <- xx6[order(-xx6[,3]),]  #以第3列降序排序

