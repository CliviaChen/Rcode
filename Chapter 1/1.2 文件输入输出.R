setwd("C:/Users/Clover/Desktop/Rcode/Chapter 1")

###### 1.读取脚本文件 ######
file.edit("")
file.edit("", encoding = "UTF-8")


###### 2.保存脚本文件 ######
sink("sink.R")
x <- 2
y <- x*2
cat("x=", x, "\n")
cat("y=", y)
sink()


###### 3.运行脚本文件 ######
source("sink.R")


###### 4.Save environment/history 保存工作空间/历史 ######
save.image("data.RData")        #load("data.RData")
savehistory("his.Rhistory")     #loadhistory("his.Rhistory")


###### 5.Save image 保存图形文件 ######
# Save as pdf
pdf("figure 1.pdf")
plot(1:10, 2:11, type = "l")
dev.off()

# Save as png
png("figure 1.png")
plot(1:10, 2:11, type = "l")
dev.off()

# Save as jpg
jpg("figure 1.jpg")
plot(1:10, 2:11, type = "l")
dev.off()

# Save as bmp
bmp("figure 1.bmp")
plot(1:10, 2:11, type = "l")
dev.off()


###### 6.列出文件目录 ######
list.dirs("C:\\Users\\Clover\\Desktop\\Rcode\\")
list.files("C:\\Users\\Clover\\Desktop\\Rcode\\Chapter 1")
