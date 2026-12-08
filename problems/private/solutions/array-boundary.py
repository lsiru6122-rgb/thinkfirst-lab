def last_index_of(values, target):
    found = -1
    for index, value in enumerate(values):
        if value == target:
            found = index
    return found
