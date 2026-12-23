set.seed(123)
x <- sample(-5:5, 10, replace = TRUE)
x1 <- 1+abs(x)

x2 <- x
x2[x<0] <- NA
x2[is.na(x2)] <- 0

m <- matrix(sample(1:100, 16), nrow = 4, ncol = 4)
m1 <- m[lower.tri(m)]
m2 <- m[upper.tri(m)]

