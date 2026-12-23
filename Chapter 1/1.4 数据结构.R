setwd("C:/Users/Clover/Desktop/Rcode/Chapter 1")

############# 1.向量 #############
## 1.1 向量赋值
x <- c(1,2,3)    #等价于 x = c(1,2,3) / c(1,2,3) -> x
y <- c("fin2301","fin2302","fin2303")
z <- c(F, T, F)

# 多类型数据合并在一个向量中
x1 <- c("abc", 123)
x1
class(x1)

x2 <- c(123,TRUE)
x2
class(x2)

x3 <- c("abc",123,TRUE)
x3
class(x3)

## 1.2 向量命名
xx <- c(x=1,y=2,z=3)
xx

names(x) <- c("a", "b", "c")
names(x)[2:3] <- c("e", "f") 
x


## 1.3 自动补齐
x31 <- c(1:8)
x31 + 2
x31 + c(2,3)
x31 + c(2:4)


## 1.4 生成常用向量
# (1)生成有规律的向量
# a.用冒号
x41 <- c(1:10)
x41
x42 <- c(10:1)
x42

# b. seq()函数
y41 <- seq(1,9)
y41
y42 <- seq(1,9,by=2)
y42
y43 <- seq(1,12,length=5)
y43

# c. rep()函数
rep(c(1,2), 3)
rep(c(1,2), 3, each=2)
rep(c(1,2), c(2,3))

# d. paste()函数
paste("A", 1:6, sep="-")

# (2)生成随机数
sample(1:20,5,replace=FALSE,prob=NULL)
runif(5,min=1,max=3)


## 1.5 访问向量中的元素
x <- c(1:10)
x[5]
x[c(2,5)] <- c(NA,2)
x
x[x<6]
x[!is.na(x)]


############# 2.矩阵 #############
## 1.创建矩阵
x1820 <- matrix(1:12, nrow=3, ncol=4)
x1820

xx1820 <- 1:12
dim(xx1820) <- c(3,4)

x1820 <- matrix(1:12, nrow=3, ncol=4, dimnames = list(letters[1:3], LETTERS[23:26]))

rownames(x1820)[2] <- "d"
colnames(x1820)[1] <- NA

diag(4)
diag(1:4)


## 2.矩阵运算
A <- x1820
B <- t(x1820)
C1 <- A %*% B
C1
C2 <- x1820 * x1820
C2



############# 3.列表 #############
stuID <- c(102,118,213,323,231) ###输入学生学号
stuage <- c(20,21,22,21,22) ###输入学生年龄
stuclass <- c("cx","cx","cx","cx","sy") ###输入学生所在班级
stuperf <- c("excellent","average","good","poor","average") ###输入学生成绩

stud <- list(stuID, stuage, stuclass, stuperf)
stud[[1]]
stud[[1]][3]

stud <- list("stuID"=stuID, stuage, stuclass, stuperf)
stud$stuID
stud$stuID[3]

x <- as.list(stuID)
stud0 <- unlist(stud)
stud0



############# 4.数据框 #############
stuID <- c(102,118,213,323,231) ###输入学生学号
stuage <- c(20,21,22,21,22) ###输入学生年龄
stuclass <- c("cx","cx","cx","cx","sy") ###输入学生所在班级
stuperf <- c("excellent","average","good","poor","average") ###输入学生成绩

stud <- data.frame(stuID, stuage,stuclass, stuperf)

row.names(stud) <- c("王一","张二","赵三","李四","刘五") ###修改行名
colnames(stud) <- c("A","B","C","D") ###修改列名
stud <- data.frame("学号"=stuID,"年龄"=stuage,"班级"=stuclass,"成绩"=stuperf) ###修改列名

stud[1,]
stud[,2]
stud[1,2]
stud$学号

stud$年龄 <- stud$年龄 + 5
stud$成绩 <- c("优","中","良","及格","中")

attach(stud)
年龄
detach(stud)



############# 5.数组 #############
# 创建数组
dim1 <- c("A1","A2")
dim2 <- c("B1","B2","B3")
dim3 <- c("C1","C2","C3","C4")
Z <- array(1:24,c(2,3,4), dimnames = list(dim1,dim2,dim3))
Z

# 访问数组中的元素
Z[2,,]

# 矩阵转换为数组
xx <- 1:24
dim(xx) <- c(2,3,4)
xx



############# 6.因子 #############
# 创建因子
stuperf <- c("excellent","average","good","poor","average")
stuperf1 <- factor(stuperf)
stuperf1

stuperf1 <- factor(stuperf, levels = c("excellent","good","average","poor"))
stuperf1

# 因子的应用
xx <- c(1,2,3,2,1,3)     
fxx <- factor(xx,labels = c("Small","Medium","Large"))  #将数值型变量转化为分类
fxx

zz <- c("A","B","C","A","C")
zz1 <- factor(zz, levels = c("A","B","C"), exclude = "B") #剔除某一些水平
zz1

levels(zz1)  #提取分类
