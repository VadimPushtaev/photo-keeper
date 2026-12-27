import PhotoKeeper.Storage.Host

namespace PhotoKeeper.Remote
open LeanPy.Python (Py)

private def decodeJson (action : IO Py) : IO Py := do
  try action catch err =>
    if Storage.exceptionIs err "JSONDecodeError" || Storage.exceptionIs err "ValueError" then
      throw (IO.userError "rclone returned invalid listing JSON.")
    throw err

/-- CPython's JSON decoder preserves lone surrogate escapes used for Unix byte names. Its
raw_decode interface returns the next offset, so the complete listing never needs a JSON tree. -/
def visitListingRows (bytes : Py) (visit : Py → IO Unit) : IO Unit := do
  let invalid := IO.userError "rclone returned invalid listing JSON."
  let text ← try bytes.callMethod "decode" #[← Py.ofString "utf-8"] catch err =>
    if Storage.exceptionIs err "UnicodeDecodeError" then throw invalid else throw err
  let decoder ← (← Storage.call "json" "JSONDecoder" #[]).getAttr "raw_decode"
  let whitespace ← (← Storage.call "re" "compile" #[← Py.ofString "[ \t\r\n]*"]).getAttr "match"
  let skipSpace : Int → IO Int := fun pos => do
    let m ← whitespace.call #[text, ← Py.ofInt pos]
    (← m.callMethod "end" #[]).toInt
  let length ← text.length
  let token : Int → IO String := fun pos => do
    if pos ≥ length then return ""
    (← text.getItem (← Py.ofInt pos)).toString'
  let mut pos ← skipSpace 0
  if (← token pos) != "[" then
    discard <| decodeJson (Storage.call "json" "loads" #[text])
    throw <| IO.userError "rclone returned an invalid file listing."
  pos ← skipSpace (pos + 1)
  if (← token pos) != "]" then
    -- Every element consumes at least one character; the JSON decoder supplies its end.
    for _ in [:length.toNat] do
      let pair ← decodeJson (decoder.call #[text, ← Py.ofInt pos])
      visit (← pair.getItem (← Py.ofInt 0))
      pos ← skipSpace (← (← pair.getItem (← Py.ofInt 1)).toInt)
      match ← token pos with
      | "]" => break
      | "," => pos ← skipSpace (pos + 1)
      | _ => throw invalid
  unless (← skipSpace (pos + 1)) == length do throw invalid

end PhotoKeeper.Remote
