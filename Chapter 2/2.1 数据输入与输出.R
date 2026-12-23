setwd("C:/Users/Clover/Desktop/Rcode/Chapter 2")

########## 1.数据输入  ##########
##### 1.1 手工输入 #####
# c()
x <- c(1:6)
.abc <- 6
ls()
ls(all.names=TRUE)

# scan()
y <- scan()  #数值型
y1 <- scan(what="")   #字符型
y2 <- scan(what=list(学号=0,姓名="",成绩=0))   #输入列表，=0表示输入数值型变量
y3 <- matrix(scan(), ncol=2, byrow=TRUE)    #输入矩阵

# edit()
xx <- data.frame(age=numeric(0), id=numeric(0), name=character(0))  #建立数据框
xx <- edit(xx)   #编辑数据框
fix(xx)


##### 1.2 读取R包中数据 #####
data()
data(package = .packages(all.available = TRUE))
data(package="ggplot2")    #查看ggplot2包中的数据
xx2 <- ggplot2::economics   #获取ggplot2包中的数据economics


##### 1.3 读取文本文件的数据 #####
xx3 <- read.table("data/economics.txt", header = T, sep="")
xx31 <- read.delim("data/economics.txt", header = T, sep="")


##### 1.4 读取Excel数据 #####
# csv
xx4 <- read.csv("data/txhousing.csv",header = T, sep=",")

# xls和xlsx
xx41 <- read.table("clipboard", header = T, sep="\t", stringsAsFactors = F) #将剪贴板上的内容输出

install.packages("readxl")
library("readxl")
xx42 <- read_excel("data/txhousing.xlsx", col_names = T, na="", skip=0)



##### 1.5 读取SAS、SPSS、Stata数据 #####
install.packages("foreign")
library("foreign")
xx51 <- read.dta("data/economics.dta")

install.packages("Hmisc")
library("Hmisc")
xx52 <- stata.get("data/economics.dta")



##### 1.6 读取网页中数据 #####
### 网页数据 ###
install.packages("pedquant")
library(pedquant)

#股票数据
stock <- md_stock("000001.SS", 
                  from="2026-01-01", to="2026-08-30", 
                  source="163", sleeping=1) #从网易财经读取上证000001的股票数据
stock.m <- pq_freq(stock, freq="monthly")   #将日度数据转换成月度

stock0 <- data.frame(stock[[1]])

#汇率数据
exrate1 <- md_forex("eurusd", type="real")  #从新浪财经获取当天汇率
exrate2 <- md_forex(c("eurusd", "cnyusd", "jpyusd"), type="real")

exrate11 <- md_forex("eurusd", from = "2026-09-01", to = "2026-09-20")
exrate11 <- ed_fred("DEXUSEU", from = "2026-09-01", to = "2026-09-20")  #从FRED获取历史数据


### WDI数据库 ###
install.packages("WDI")
library(WDI)
WDIsearch(string = "current account")  ###搜素"current account"相关的指标
ca.wdi <- WDI(country = "all", indicator = "BN.CAB.XOKA.GD.ZS", start = 1990, end = 2019)
ca.wdi.china <- WDI(country = "CHN", indicator = "BN.CAB.XOKA.GD.ZS", start = 1990, end = 2019)


########## 2.数据输出  ##########
x02 <- data.frame(stunames=c("王一","张二","陈三","李四","孙六"), 
                  age=c(20,21,20,22,19), per=c(60,50,70,80,90)) #产生数据框
#将其保存为文本格式
write.table(x02, file = "x02.txt", row.names = F, quote = F)
#将其保存为csv格式
write.csv(x02, file = "x02.csv", row.names = F, quote = F, fileEncoding = "GB18030")
#保存为R格式文件
save(x02, file = "x02.Rdata")

