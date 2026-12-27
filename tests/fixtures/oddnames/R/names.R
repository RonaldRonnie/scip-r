`f<-` <- function(x, value) x
"g<-" <- function(x, value) x
print.demo <- function(x, ...) invisible(x)
"[.demo" <- function(x, i) `f<-`(x, i)
`%+%` <- function(a, b) p.adjust(a) + base::`[[`(b, 1)
`a b` <- 1
`tick\`ed` <- 2
café <- 3
.hidden <- function(x) `names<-`(x, stats::"p.adjust"(x))

setClass("my.class", representation(n.max = "numeric"))
setClass("child", contains = "my.class")
setGeneric("area", function(shape, other) standardGeneric("area"))
setMethod("area", signature("my.class", "data.frame"), function(shape, other) 1)
setMethod("area", "my.class", function(shape, other) 2)
setMethod("[", "my.class", function(x, i, ...) x)

Counter <- R6::R6Class("Counter", public = list(
  n.max = 0,
  add.one = function() self$n.max + 1
))
