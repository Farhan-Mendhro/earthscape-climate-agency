#!/usr/bin/env Rscript
# Independent check of climate statistics and correlations (base R only).
# Usage: Rscript validate_analysis.R INPUT.csv STATS.csv CORR.csv [--overwrite]
# Same field, missing-value and duplicate rules as the Python reader.
# R loads the whole file into memory.

fields <- c("source", "location", "date", "variable", "value", "unit")
missing_text <- c("", "na", "n/a", "nan", "null", "none", "missing")
missing_codes <- c(-999, -999.9, -9999)
precipitation <- c("PRECTOTCORR", "PRCP", "PRECIPITATION")
number_pattern <- "^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]+)?$"

read_records <- function(path) {
  data <- read.csv(path, colClasses = "character", na.strings = character(0),
                   check.names = FALSE, fileEncoding = "UTF-8-BOM")
  if (!identical(names(data), fields)) {
    stop("header must be: ", paste(fields, collapse = ","))
  }
  data[] <- lapply(data, trimws)
  data$variable <- toupper(data$variable)

  is_missing <- tolower(data$value) %in% missing_text
  is_number <- !is_missing & grepl(number_pattern, data$value)
  number <- rep(NA_real_, nrow(data))
  number[is_number] <- as.numeric(data$value[is_number])
  valid <- is_missing | (is_number & is.finite(number))
  number[number %in% missing_codes] <- NA

  day <- as.Date(data$date, format = "%Y-%m-%d")
  valid <- valid & grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", data$date) & !is.na(day)
  for (field in c("source", "location", "variable", "unit")) {
    valid <- valid & data[[field]] != ""
  }
  bad_rain <- data$variable %in% precipitation & !is.na(number) & number < 0
  bad_humidity <- data$variable == "RH2M" & data$unit == "%" &
    !is.na(number) & (number < 0 | number > 100)
  valid <- valid & !bad_rain & !bad_humidity

  data$value <- number
  data <- data[valid, ]
  key <- c("source", "location", "date", "variable", "unit")
  repeated <- duplicated(data[, key])
  exact <- duplicated(data[, c(key, "value")])
  list(data = data[!repeated, ], invalid = sum(!valid),
       duplicate = sum(repeated & exact), conflicting = sum(repeated & !exact))
}

calculate_statistics <- function(data) {
  groups <- split(data, list(data$source, data$location, data$variable,
                             data$unit), drop = TRUE)
  do.call(rbind, lapply(groups, function(group) {
    values <- group$value[!is.na(group$value)]
    count <- length(values)
    summarise <- function(f) if (count > 0) f(values) else NA_real_
    data.frame(
      source = group$source[1], location = group$location[1],
      variable = group$variable[1], unit = group$unit[1],
      valid_count = count, missing_count = nrow(group) - count,
      mean = summarise(mean), median = summarise(median),
      standard_deviation = if (count > 1) sd(values) else NA_real_,
      minimum = summarise(min), maximum = summarise(max),
      total = if (group$variable[1] %in% precipitation) summarise(sum) else NA_real_
    )
  }))
}

calculate_correlations <- function(data) {
  rows <- list()
  for (group in split(data, list(data$source, data$location), drop = TRUE)) {
    group$series <- paste0(group$variable, " [", group$unit, "]")
    series <- sort(unique(group$series), method = "radix")
    if (length(series) < 2) next
    for (pair in combn(series, 2, simplify = FALSE)) {
      both <- merge(group[group$series == pair[1], c("date", "value")],
                    group[group$series == pair[2], c("date", "value")], by = "date")
      both <- both[complete.cases(both), ]
      pearson <- spearman <- NA_real_
      if (nrow(both) >= 3 && length(unique(both$value.x)) > 1 &&
          length(unique(both$value.y)) > 1) {
        pearson <- cor(both$value.x, both$value.y)
        spearman <- cor(both$value.x, both$value.y, method = "spearman")
      }
      rows[[length(rows) + 1]] <- data.frame(
        source = group$source[1], location = group$location[1],
        variable_1 = pair[1], variable_2 = pair[2],
        paired_days = nrow(both), pearson = pearson, spearman = spearman)
    }
  }
  if (length(rows) == 0) {
    return(data.frame(source = character(0), location = character(0),
                      variable_1 = character(0), variable_2 = character(0),
                      paired_days = integer(0), pearson = numeric(0),
                      spearman = numeric(0)))
  }
  do.call(rbind, rows)
}

main <- function() {
  args <- commandArgs(trailingOnly = TRUE)
  overwrite <- "--overwrite" %in% args
  args <- args[args != "--overwrite"]
  if (length(args) != 3) {
    stop("usage: Rscript validate_analysis.R INPUT.csv STATS.csv CORR.csv [--overwrite]")
  }
  if (anyDuplicated(normalizePath(args, mustWork = FALSE))) {
    stop("input and output files must all differ")
  }
  if (!overwrite && any(file.exists(args[2:3]))) {
    stop("output exists; use --overwrite to replace it")
  }
  result <- read_records(args[1])
  if (nrow(result$data) == 0) stop("no valid records found")
  for (path in args[2:3]) {
    dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
  }
  write.csv(calculate_statistics(result$data), args[2], row.names = FALSE, na = "")
  write.csv(calculate_correlations(result$data), args[3], row.names = FALSE, na = "")
  cat("Valid records:", nrow(result$data), "\n")
  cat("Invalid:", result$invalid, "Duplicate:", result$duplicate,
      "Conflicting:", result$conflicting, "\n")
}

main()
