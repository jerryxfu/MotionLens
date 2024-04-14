def point_distance(point1, point2):
    """
    Calculate the Euclidean distance between two points.
    :param point1: A tuple representing the first point (x1, y1).
    :param point2: A tuple representing the second point (x2, y2).
    :return: The Euclidean distance between the two points.
    """
    x1, y1 = point1
    x2, y2 = point2
    return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5


def direction(A, B, C):
    """
    Compute the direction of the turn formed by points A, B, and C.
    Returns a positive value for counterclockwise turn, negative for clockwise, and zero if the points are collinear.
    """
    return (C[1] - A[1]) * (B[0] - A[0]) - (B[1] - A[1]) * (C[0] - A[0])


def on_segment(A, B, C):
    """
    Check if point C lies on the line segment AB.
    """
    return min(A[0], B[0]) <= C[0] <= max(A[0], B[0]) and min(A[1], B[1]) <= C[1] <= max(A[1], B[1])


def point_in_triangle(P, A, B, C):
    """
    Checks whether a point P is inside the triangle ABC.
    """
    # Compute the directions
    d1 = direction(A, B, P)
    d2 = direction(B, C, P)
    d3 = direction(C, A, P)

    # Check if the point lies on the same side of each line
    if (d1 >= 0 and d2 >= 0 and d3 >= 0) or (d1 <= 0 and d2 <= 0 and d3 <= 0):
        return True

    # Special case: Check if the point lies on any of the lines
    if on_segment(A, B, P) or on_segment(B, C, P) or on_segment(C, A, P):
        return True

    return False


def line_segments_intersect(A, B, C, D):
    """
    Checks whether the line segment AB intersects with the line segment CD.
    """
    # Compute the four directions
    d1 = direction(A, B, C)
    d2 = direction(A, B, D)
    d3 = direction(C, D, A)
    d4 = direction(C, D, B)

    # If the segments AB and CD intersect, the directions of the two pairs of points must have different signs
    if ((d1 > 0 > d2) or (d1 < 0 < d2)) and ((d3 > 0 > d4) or (d3 < 0 < d4)):
        return True

    # Special case: Check if any of the points lie on the other segment
    if d1 == 0 and on_segment(A, B, C):
        return True
    if d2 == 0 and on_segment(A, B, D):
        return True
    if d3 == 0 and on_segment(C, D, A):
        return True
    if d4 == 0 and on_segment(C, D, B):
        return True

    return False


def line_intersects_triangle(robot_path, triangle):
    """
    Checks whether a line completely passes through a triangle.
    """
    A, B, C = triangle
    intersect_count = 0
    for i in range(len(robot_path) - 1):
        P1, P2 = robot_path[i], robot_path[i + 1]
        # Check if the line segment from P1 to P2 intersects with any side of the triangle
        if line_segments_intersect(P1, P2, A, B):
            intersect_count += 1
        if line_segments_intersect(P1, P2, B, C):
            intersect_count += 1
        if line_segments_intersect(P1, P2, C, A):
            intersect_count += 1
        # If the line segment intersects with at least two sides, return True
        if intersect_count >= 2:
            return True
    return False
