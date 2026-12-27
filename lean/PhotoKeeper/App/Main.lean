import PhotoKeeper.App.Arguments
import PhotoKeeper.App.Runner
import PhotoKeeper.Config.Load
import LeanPy.Attr

namespace PhotoKeeper.App
open LeanPy.Python

def execute (args : Arguments) : IO Nat := do
  if let .login := args.command then
    unless ← (← Storage.call "os.path" "exists" #[← hostText args.config]).toBool do
      Remote.Transport.configure {}
      return 0
  let cfg ← try Config.load args.config catch err =>
    unless Config.isInvalid err do throw err
    report err
    return 2
  match args.command with
  | .login =>
    Remote.Transport.configure {config := cfg.rcloneConfig}
    return 0
  | .check =>
    stdout s!"Configuration valid: {cfg.chains.length} chain(s)."
    return 0
  | .list =>
    for c in cfg.chains do stdout (c.name ++ "\t" ++ (if c.enabled then "enabled" else "disabled"))
    return 0
  | .run name dry =>
    let some chain := cfg.chains.find? (fun c => c.name.toUTF8 == name) | do
      errorBytes ("Unknown chain: ".toUTF8 ++ name)
      return 2
    unless chain.enabled do
      error s!"Chain {← Config.Host.reprText chain.name} is disabled."
      return 2
    let counts ← runChain cfg.rcloneConfig chain dry
    stdout (counts.summary chain.name dry)
    return if counts.failed == 0 then 0 else 1

@[python "run_cli"] def runCLI (argv : List (List Nat)) : IO Nat := do
  init ()
  try
    match ← parseArguments (argv.toArray.map fun arg => ⟨arg.toArray.map Nat.toUInt8⟩) with
    | .inr exitCode => return exitCode
    | .inl args => execute args
  catch err =>
    if interrupted err then
      error "Interrupted."
      return 130
    report err
    return 1

end PhotoKeeper.App
