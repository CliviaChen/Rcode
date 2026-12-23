
##### 1.扩展包 #####
# 安装
install.packages("ggplot2")
install.packages("ggplot2", "dir")  #指定安装在某一目录下

# 加载
library(ggplot2)


##### 2.获得帮助 #####
help("ggplot2")   #获得加载包的帮助
?ggplot2

help(read.csv)   #获得命令的帮助
?read.csv

example(read.csv)   #获得命令使用的具体案例


##### 3.R工作空间 #####
getwd()  #获取当前目录

setwd("C:\\Users\\Clover\\Desktop\\Rcode\\Chapter 1")   #设置目录
setwd("C:/Users/Clover/Desktop/Rcode/Chapter 1")

dir.create("C:/Users/Clover/Desktop/R")   #逐层生成未存在的文件夹
dir.create("C:/Users/Clover/Desktop/R/Chapter 1")

# 其他函数
ls()           #列出当前所有对象
rm(a)          #删除某对象
rm(list=ls())  #删除空间中所有对象
q()

