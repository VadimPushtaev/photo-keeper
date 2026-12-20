import PhotoKeeper.Bindings.Step

namespace PhotoKeeper.Bindings

theorem slots_preserve_all_route_positions (s : StepOptions) :
    output_slots s = none :: (List.range s.routeCount).map some := by
  simp [output_slots, StepConfig.outputLayouts, List.map_map, Function.comp_def]

end PhotoKeeper.Bindings
