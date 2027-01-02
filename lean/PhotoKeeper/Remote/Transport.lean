import PhotoKeeper.App.Types
import PhotoKeeper.Storage.Host
import PhotoKeeper.Remote.RcloneListing

namespace PhotoKeeper.Remote.Transport
open LeanPy.Python (Py)

def manifest (paths : Array ByteArray) : ByteArray :=
  paths.foldl (fun b p => (b ++ p).push 10) .empty

def scope (source : String) : String :=
  String.intercalate ":" ((source.splitOn ":").drop 1)

def atRoot (source : String) : Bool := ["", "/"].contains (scope source)

def canDelete (source : String) : Bool :=
  let parts := ((scope source).splitOn "/").dropWhile String.isEmpty
  parts.head?.any fun p => p.toLower != ".photo-keeper-cleanup"

def copyFlags : List String := ["--files-from-raw", "-", "--no-traverse", "--no-unicode-normalization",
  "--transfers", "4", "--stats", "5s", "--stats-one-line", "--stats-log-level", "NOTICE", "--"]

def deleteFlags : List String := ["--files-from-raw", "-", "--no-traverse",
  "--no-unicode-normalization", "--retries", "1", "--"]

/-- CPython owns signal delivery and converts OS paths in the process argv. The Lean caller
specifies the command, manifest, inheritance and all rclone flags. Output remains binary so
an embedded NUL can never shorten a checksum. -/
private def process (client : App.Client) (op : String) (args : Array ByteArray)
    (input : Option ByteArray := none) (inherit : Bool := false)
    (passFds : Array Py := #[]) : IO Py := do
  let mut argv := #[← Py.ofString "rclone"]
  if let some cfg := client.config then argv := argv ++ #[← Py.ofString "--config", ← Storage.pyPath cfg]
  if let some rate := client.rate then
    argv := argv ++ #[← Py.ofString "--tpslimit", ← Py.ofString rate,
      ← Py.ofString "--tpslimit-burst", ← Py.ofString "1"]
  argv := (argv.push (← Py.ofString op)) ++ (← args.mapM Storage.pyPath)
  let stdin ← match input with
    | none => Py.none ()
    | some bytes => do Storage.call "os" "fsencode" #[← Storage.pyPath bytes]
  let reply ← try
    Storage.callKw "subprocess" "run" #[← Py.ofList argv]
      #[("input", stdin), ("pass_fds", ← Py.ofList passFds), ("capture_output", ← Py.ofBool (!inherit))]
  catch err =>
    if Storage.exceptionIs err "FileNotFoundError" then
      throw <| IO.userError "rclone is required and must be available on PATH."
    throw err
  let code ← (← reply.getAttr "returncode").toInt
  if code != 0 then
    let mut msg := s!"rclone {op} failed (exit {code})"
    if !inherit then
      let detail ← (← reply.getAttr "stderr").callMethod "decode" #[← Py.ofString "utf-8", ← Py.ofString "replace"]
      let detail := String.fromUTF8! (← Storage.fromPath (← detail.callMethod "strip" #[]))
      if !detail.isEmpty then msg := msg ++ ": " ++ detail
    throw <| IO.userError msg
  reply.getAttr "stdout"

def configure (client : App.Client) : IO Unit := discard (process client "config" #[] none true)

def listing (client : App.Client) (source : String) (recursive : Bool) : IO Py := do
  let opts := ["--files-only", "--hash"] ++ (if recursive then ["--recursive"] else []) ++ ["--", source]
  process client "lsjson" (opts.toArray.map String.toUTF8)

def download (client : App.Client) (source : String) (target : ByteArray)
    (paths : Array ByteArray) (lockFd : Py) : IO Unit := do
  let args := (copyFlags.toArray.map String.toUTF8) ++ #[source.toUTF8, target]
  discard <| process client "copy" args (some (manifest paths)) true #[lockFd]

def deleteFiles (client : App.Client) (source : String) (paths : Array ByteArray) : IO Unit := do
  if paths.isEmpty then return
  let foldedSource ← (← (← Py.ofString source).callMethod "casefold" #[]).toString'
  unless canDelete foldedSource do
    throw <| IO.userError "Source cleanup requires a named folder outside the recovery area."
  discard <| process client "delete" ((deleteFlags ++ [source]).toArray.map String.toUTF8) (some (manifest paths))

def hashsum (client : App.Client) (kind : String) (path : ByteArray) : IO String := do
  let result ← process client "hashsum" #[kind.toUTF8, "--".toUTF8, path]
  let tokens ← result.callMethod "split" #[← Py.none (), ← Py.ofInt 1]
  if (← tokens.length) > 0 then
    let token ← tokens.getItem (← Py.ofInt 0)
    let bytes := Storage.fromHex (← (← token.callMethod "hex" #[]).toString')
    if let some value := String.fromUTF8? bytes then
      if let some length := RcloneListing.algorithms.lookup kind then
        if RcloneListing.validDigest length value then return value.toLower
  throw <| Storage.pathError (s!"rclone returned an invalid {kind} checksum for ".toUTF8 ++ path ++ ".".toUTF8)

end PhotoKeeper.Remote.Transport
