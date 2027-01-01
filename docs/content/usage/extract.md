---
title: "2. Extracting Birthmarks (`extract` command)"
description: "How to extract birthmarks from Oinkie IR (P-code JSON files)."
date: 2026-06-22
draft: false
weight: 40
---

{{< katex >}}

The **extract** command analyzes the lifted OIR (JSON) files and extracts specified types of birthmarks. A software birthmark represents a distinct structural or semantic characteristic of a program (like instruction types or external function dependencies) that remains stable across compilation variations.

---

## 🏃 Usage

```sh
oinkie extract [OPTIONS] [FILES]...
```

### Arguments

* `<FILES>...`  
  Path to the OIR JSON files (previously generated via the `lift` command) from which to extract birthmarks.

### Options

* `-d, --dest <DIRECTORY>`  
  Specify the destination directory for saving the extracted birthmark files. Defaults to the `./birthmarks` directory. `[default: birthmarks]`
* `-b, --birthmark-type <BIRTHMARK_TYPE>`  
  The type and representation structure of the birthmark to extract. Defaults to `op-seq`. `[default: op-seq]`  
  *Refer below for a full list of supported birthmark types.*
* `-S, --skip`  
  Skip the extraction process if the output birthmark file already exists.
* `--threads <N>`  
  The number of threads to compute on, for every part of the command that runs in parallel. `[default: one per core]`

---

## 🧪 Birthmark Types and Structural Representation

Software birthmarks are categorized by their **underlying element types** and their **representation structures**.

### 1. Element Types

* **`op` (Opcode):** Focuses on the types of P-code instructions being executed (e.g., `INT_ADD`, `COPY`, `CALL`).
* **`fc` (Function Calls):** Focuses on calls made to external systems, libraries, or internal functions (e.g., `_printf`, `_atoll`).
* **Opcode \\(k\\)-grams (`op-1gram` to `op-8gram`):** Focuses on sequences of sequential P-code operations of length \\(k\\). For example, `op-3gram` processes sliding windows of 3 instructions.

### 2. Structural Representations

For any given element type, **oinkie** can format the collection using one of three structures:

* **`seq` (Sequence):** Retains the absolute order of elements as they appear in each function. Comparison is sensitive to the exact execution path/order.
* **`freq` (Frequency):** Stores elements along with their respective frequency of occurrence (histogram-like). This abstracts away the exact order but retains density/quantity characteristics.
* **`set` (Set):** Keeps unique elements without duplicate values or order information. This is highly robust against instruction shuffling.

### Common Combinations (Examples)

* **`op-seq`** (Default): Sequential instruction listing.
* **`fc-freq`**: How many times each function is called.
* **`op-3gram-seq`**: Sequences of 3 sequential operations.
* **`op-set`**: The set of unique opcodes used.

To list all possible birthmark configurations supported by your current installation, run:

```sh
oinkie info
```

---

## 📄 The Birthmark JSON Schema

`extract` writes one birthmark file per program. This is the `op-seq` birthmark of a program with one function:

```json
{
  "metadata": {
    "file_name": "hello_clang",
    "path": "testdata/bin/hello_clang",
    "extracted_at": "2026-10-04T23:52:49.936659Z",
    "duration": 62958,
    "birthmark_type": "OpSeq",
    "ir": "ghidra-pcode"
  },
  "elements": [
    {
      "name": "entry",
      "data": {
        "Seq": ["CALL", "COPY", "COPY", "RETURN"]
      }
    }
  ]
}
```

### JSON Property Descriptions

* **`metadata`**: What the birthmark was extracted from, and how.
  * **`file_name`**: The file name of the binary, the last component of `path`.
  * **`path`**: The path of the binary the program was lifted from, as the lifter recorded it.
  * **`extracted_at`**: When the birthmark was extracted, in UTC (RFC 3339).
  * **`duration`**: How long the extraction took, in nanoseconds.
  * **`birthmark_type`**: Which birthmark this is, spelled as in the table below.
  * **`ir`**: The intermediate representation the program was lifted to: `ghidra-pcode`, `ida-microcode`, `binary-ninja-llil`, `binary-ninja-mlil` or `binary-ninja-hlil`. A file without it is read as `ghidra-pcode`.
* **`elements`**: An array with one object for each function of the program, in the lifted program's order.
  * **`name`**: The name of the function, as the lifter recorded it.
  * **`data`**: The elements of the function: an object with a single key, which says how they are held.

Two birthmarks can be compared only when both `birthmark_type` and `ir` are the same.

### `birthmark_type` and `data`

The birthmark type decides the key in `data`. For \\(k\\)-grams, `birthmark_type` is an object holding \\(k\\), shown here for \\(k = 3\\).

| `-b` | `birthmark_type` | Key in `data` |
| --- | --- | --- |
| `op-seq` | `"OpSeq"` | `Seq` |
| `op-set` | `"OpSet"` | `Set` |
| `op-freq` | `"OpFreq"` | `Freq` |
| `fc-seq` | `"FcSeq"` | `Seq` |
| `fc-set` | `"FcSet"` | `Set` |
| `fc-freq` | `"FcFreq"` | `Freq` |
| `op-3gram-seq` | `{"OpKgramSeq": 3}` | `KgramSeq` |
| `op-3gram-set` | `{"OpKgramSet": 3}` | `KgramSet` |
| `op-3gram-freq` | `{"OpKgramFreq": 3}` | `KgramFreq` |

Under each key, the function above is written as:

| Key | Value | Example |
| --- | --- | --- |
| `Seq` | The elements in order, repeats included. | `["CALL", "COPY", "COPY", "RETURN"]` |
| `Set` | Each distinct element once, sorted. | `["CALL", "COPY", "RETURN"]` |
| `Freq` | An object from each element to how often it occurs, sorted by element. | `{"CALL": 1, "COPY": 2, "RETURN": 1}` |
| `KgramSeq` | The \\(k\\)-grams in order, repeats included, each an array of \\(k\\) operations. | `[["CALL", "COPY", "COPY"], ["COPY", "COPY", "RETURN"]]` |
| `KgramSet` | Each distinct \\(k\\)-gram once, sorted. | `[["CALL", "COPY", "COPY"], ["COPY", "COPY", "RETURN"]]` |
| `KgramFreq` | An array of `[k-gram, count]` pairs, sorted by \\(k\\)-gram. | `[[["CALL", "COPY", "COPY"], 1], [["COPY", "COPY", "RETURN"], 1]]` |

The elements are operation names for the `op` types and the names of the called functions for the `fc` types. A function with no elements has an empty array or object. A `Freq` or `KgramFreq` that lists the same element twice is refused when the file is read.
