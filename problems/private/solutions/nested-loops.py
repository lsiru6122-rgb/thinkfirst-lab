def count_rows_at_least(rows, threshold):
    counts = []
    for row in rows:
        count = 0
        for value in row:
            if value >= threshold:
                count += 1
        counts.append(count)
    return counts
