import PhotoKeeper.App.Console

namespace PhotoKeeper.App
open LeanPy.Python

inductive Command
  | check | list | login | run (chain : ByteArray) (dry : Bool)

structure Arguments where
  config : ByteArray
  command : Command

private def option (parser : Py) (method : String) (args : Array Py)
    (kwargs : Array (String × Py)) : IO Py := do
  (← parser.getAttr method).callKw args kwargs

private def subcommand (commands : Py) (name help : String) : IO Py := do
  option commands "add_parser" #[← Py.ofString name] #[("help", ← Py.ofString help)]

/-- Use argparse for the installed CLI's option grammar, help text and errors. Its
SystemExit is returned to the launcher so callers can inspect the status. -/
def parseArguments (argv : Array ByteArray) : IO (Arguments ⊕ Nat) := do
  let parser ← Storage.callKw "argparse" "ArgumentParser" #[]
    #[("prog", ← Py.ofString "photo-keeper"),
      ("description", ← Py.ofString "Configurable backup chains for photos and other media.")]
  discard <| option parser "add_argument" #[← Py.ofString "--config"]
    #[("default", ← Py.ofString "config.toml"), ("help", ← Py.ofString "TOML configuration (default: config.toml)")]
  let commands ← option parser "add_subparsers" #[]
    #[("dest", ← Py.ofString "command"), ("required", ← Py.ofBool true)]
  discard <| subcommand commands "check-config" "Validate the chain configuration"
  discard <| subcommand commands "list-chains" "List configured chains and their enabled status"
  discard <| subcommand commands "login" "Open interactive rclone remote setup"
  let run ← subcommand commands "run" "Run the configured chain steps once and exit"
  discard <| option run "add_argument" #[← Py.ofString "chain"]
    #[("help", ← Py.ofString "Name of the configured chain")]
  discard <| option run "add_argument" #[← Py.ofString "--dry-run"]
    #[("action", ← Py.ofString "store_true"), ("help", ← Py.ofString "Inspect destinations without writing files")]
  let args ← try
    parser.callMethod "parse_args" #[← Py.ofList (← argv.mapM hostText)]
  catch ex =>
    if let .userError msg := ex then
      if let some tail := msg.dropPrefix? "SystemExit: " then
        if let some code := tail.toString.toNat? then return .inr code
    throw ex
  let cmd ← (← args.getAttr "command").toString'
  let op ← match cmd with
    | "check-config" => pure Command.check
    | "list-chains" => pure .list
    | "login" => pure .login
    | "run" => pure <| .run (← Storage.fromPath (← args.getAttr "chain")) (← (← args.getAttr "dry_run").toBool)
    | _ => throw (IO.userError s!"Unknown command: {cmd}")
  return .inl ⟨← Storage.fromPath (← args.getAttr "config"), op⟩

end PhotoKeeper.App
