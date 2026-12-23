setwd("C:/Users/Clover/Desktop/Rcode/Chapter 1")

##### 1.数值型 #####
x <- 12
length(x)
class(x)

x1 <- x + 12
x2 <- x/3
x3 <- x%/%7
x4 <- x%%7
x == 12
x != 12


##### 2.字符型 #####
y <- "a"
class(y)

y1 <- '我正在学习R语言'
y2 <- '我正在学习"R"语言'
y3 <- "我正在学习\"R\"语言"


##### 3.逻辑型 #####
z1 <- TRUE
z1
z2 <- FALSE
z2

z3 <- z1 + z2    #逻辑型数据可计算
z4 <- z1 * 10 + z2

z1 & z2
z1 | z2

z11 <- c(T,T,T)
z12 <- c(F,F,T)
z11 & z12



##### 4.复数型 #####
k <- 1+2i
class(k)



##### 5.判断数据类型&数据类型转换 #####
is.numeric(2025-09-15)
is.character(2025-09-15)
is.complex(k)

x <- "2010"
x1 <- x+2
x1 <- as.numeric(x)+2

as.numeric("123")
as.numeric("abc")
as.numeric(FALSE)
as.numeric(TRUE)

as.character(123)

as.logical(1)
as.logical(0)

as.complex(2)
