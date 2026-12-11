%module _layout
%{
#include <lean/lean.h>

using Layout = lean_object;
using CheckedLayout = lean_object;
using Text = lean_object;
using Bytes = lean_object;
using CheckedPath = lean_object;
extern "C" {
void lean_initialize_thread();
void lean_finalize_thread();
lean_object *initialize_PhotoKeeper_PhotoKeeper(uint8_t);
Text *pk_field_names(lean_object *);
}

static thread_local struct LeanThread {
    bool ready = false;
    void enter() { if (!ready) { lean_initialize_thread(); ready = true; } }
    ~LeanThread() { if (ready) lean_finalize_thread(); }
} lean_thread;

extern "C" uint8_t pk_check_signals(size_t thread) {
    PyEval_RestoreThread((PyThreadState *)thread);
    bool interrupted = PyErr_CheckSignals() < 0;
    PyEval_SaveThread();
    return interrupted;
}

static PyObject *path_text(lean_object *bytes) {
    return PyUnicode_DecodeUTF8((const char *)lean_sarray_cptr(bytes), lean_sarray_size(bytes), "surrogatepass");
}

extern "C" lean_object *pk_fs_call(size_t callback, size_t thread, lean_object *path, lean_object *pattern) {
    PyEval_RestoreThread((PyThreadState *)thread);
    auto name = path_text(path);
    const char *filter = lean_string_cstr(pattern);
    PyObject *value = nullptr;
    if (name) value = *filter ? PyObject_CallFunction((PyObject *)callback, "Os", name, filter)
                              : PyObject_CallOneArg((PyObject *)callback, name);
    const char *text = value ? PyUnicode_AsUTF8(value) : nullptr;
    auto reply = lean_mk_string(text ? text : "");
    Py_XDECREF(value);
    Py_XDECREF(name);
    PyEval_SaveThread();
    return reply;
}

static PyObject *handle(lean_object *owned, const char *type) {
    lean_mark_mt(owned);
    auto capsule = PyCapsule_New(owned, type, [](PyObject *c) {
        lean_thread.enter();
        lean_dec((lean_object *)PyCapsule_GetPointer(c, PyCapsule_GetName(c)));
    });
    if (!capsule) lean_dec(owned);
    return capsule;
}
%}

%typemap(in) Layout * {
    lean_thread.enter();
    $1 = (Layout *)PyCapsule_GetPointer($input, "photo_keeper.Layout");
    if (!$1) SWIG_fail;
}
%typemap(check) Layout * { lean_inc($1); }
%define CHECKED(Type, success)
%typemap(out) Type * {
    auto value = lean_ctor_get($1, 0); // Except String α
    if (lean_obj_tag($1) == 0) PyErr_SetString(PyExc_ValueError, lean_string_cstr(value));
    else { success }
    lean_dec($1);
}
%enddef
CHECKED(CheckedLayout, { lean_inc(value); $result = handle(value, "photo_keeper.Layout"); })
CHECKED(CheckedPath, { $result = path_text(value); })
%typemap(in) Text * {
    lean_thread.enter();
    Py_ssize_t n;
    auto s = PyUnicode_AsUTF8AndSize($input, &n);
    if (!s) SWIG_fail;
    $1 = lean_mk_string_from_bytes(s, n);
}
%typemap(out) Text * {
    if (!PyErr_Occurred()) $result = PyUnicode_FromString(lean_string_cstr($1));
    lean_dec($1);
}
%typemap(out) Bytes * {
    $result = path_text($1);
    lean_dec($1);
}
%typemap(out) uint8_t { $result = PyBool_FromLong($1); }
%typemap(in) size_t callback { $1 = (size_t)$input; }
%apply size_t callback { size_t kind, size_t entries };
%typemap(in, numinputs=0) size_t thread { $1 = (size_t)PyThreadState_Get(); }
%exception pk_folders { Py_BEGIN_ALLOW_THREADS $action Py_END_ALLOW_THREADS }

%inline %{
extern "C" {
CheckedLayout *pk_make(Text *);
Bytes *pk_root(Layout *);
Text *pk_fields(Layout *);
CheckedPath *pk_render(Layout *, Text *);
uint8_t pk_overlaps(Layout *, Layout *);
Text *pk_folders(Layout *, size_t kind, size_t entries, size_t thread);
}
static Text *field_names() { lean_thread.enter(); return pk_field_names(lean_box(0)); }
%}

%init %{
    static bool initialized = false;
    if (!initialized) {
        auto result = initialize_PhotoKeeper_PhotoKeeper(1);
        bool ok = lean_io_result_is_ok(result);
        lean_dec(result);
        if (!ok) { PyErr_SetString(PyExc_ImportError, "Cannot initialize Lean layout"); return -1; }
        lean_io_mark_end_initialization();
        lean_thread.ready = initialized = true;
    }
%}
