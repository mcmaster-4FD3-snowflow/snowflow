"""OR-Tools VRP solver"""
from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp

# Extra cost per second of arrival delay. Emergency (3) is pulled earlier than standard (1).
PRIORITY_ARRIVAL_COST = {0: 0, 1: 1, 2: 50, 3: 200}


def solve_vrp(
    time_matrix,
    num_vehicles,
    depot=0,
    max_shift_sec=36000,
    service_time_sec=900,
    priorities=None,
    starts=None,
):
    # starts[v] is the node vehicle v sets out from (a driver already on the road); every vehicle ends at the depot.
    if starts is None:
        manager = pywrapcp.RoutingIndexManager(len(time_matrix), num_vehicles, depot)
        start_nodes = set()
    else:
        manager = pywrapcp.RoutingIndexManager(len(time_matrix), num_vehicles, starts, [depot] * num_vehicles)
        start_nodes = set(starts)
    routing = pywrapcp.RoutingModel(manager)

    def time_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        travel_time = time_matrix[from_node][to_node]

        # Add service time when visiting a customer stop (not the depot or a driver's start position)
        service_cost = service_time_sec if to_node != depot and to_node not in start_nodes else 0
        return travel_time + service_cost

    transit_callback_index = routing.RegisterTransitCallback(time_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    # Workload balance dimension
    routing.AddDimension(transit_callback_index, 0, max_shift_sec, True, "Time")
    time_dimension = routing.GetDimensionOrDie("Time")
    time_dimension.SetGlobalSpanCostCoefficient(100)

    # Prefer visiting higher-priority sites earlier (Google never sees this).
    if priorities is not None:
        for node, priority in enumerate(priorities):
            if node == depot or node in start_nodes:
                continue
            index = manager.NodeToIndex(node)
            cost = PRIORITY_ARRIVAL_COST.get(priority, PRIORITY_ARRIVAL_COST[1])
            time_dimension.SetCumulVarSoftUpperBound(index, 0, cost)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.time_limit.seconds = 2

    solution = routing.SolveWithParameters(params)
    if not solution:
        return None

    routes = {}
    for vehicle_id in range(num_vehicles):
        index = routing.Start(vehicle_id)
        path = []
        duration = 0
        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            path.append(node)
            prev_index = index
            index = solution.Value(routing.NextVar(index))
            duration += routing.GetArcCostForVehicle(prev_index, index, vehicle_id)
        path.append(manager.IndexToNode(index))
        routes[vehicle_id] = {"stops": path, "duration_sec": duration}

    return routes