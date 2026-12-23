"""A few lines of each language for the CodeEditor page: language -> (label, file name, text)."""

from __future__ import annotations

PYTHON = '''from dataclasses import dataclass


@dataclass
class Order:
    id: int
    total: float


def total_of(orders: list[Order]) -> float:
    """Sum of the totals."""
    return sum(order.total for order in orders)


orders = [Order(1, 9.5), Order(2, 20.0)]
print(f"Total: {total_of(orders):.2f}")
'''
SAMPLES = {
    "python": ("Python", "main.py", PYTHON),
    "javascript": (
        "JavaScript",
        "main.js",
        "const orders = [9.5, 20];\n\n// Sum of the totals\nfunction totalOf(list) {\n"
        "  return list.reduce((sum, value) => sum + value, 0);\n}\n\nconsole.log(`Total: ${totalOf(orders)}`);\n",
    ),
    "typescript": (
        "TypeScript",
        "main.ts",
        "interface Order {\n  id: number;\n  total: number;\n}\n\n"
        "export const totalOf = (orders: Order[]): number =>\n  orders.reduce((sum, order) => sum + order.total, 0);\n",
    ),
    "jsx": (
        "JSX",
        "main.jsx",
        'export function Total({ value }) {\n  return <strong className="total">{value.toFixed(2)}</strong>;\n}\n',
    ),
    "tsx": (
        "TSX",
        "main.tsx",
        "type Props = { value: number };\n\nexport function Total({ value }: Props) {\n"
        '  return <strong className="total">{value.toFixed(2)}</strong>;\n}\n',
    ),
    "html": (
        "HTML",
        "index.html",
        '<!doctype html>\n<html lang="en">\n  <head>\n    <title>Orders</title>\n  </head>\n  <body>\n'
        '    <!-- the list -->\n    <ul class="orders">\n      <li>Order 1</li>\n    </ul>\n  </body>\n</html>\n',
    ),
    "css": (
        "CSS",
        "main.css",
        "/* one card for each order */\n.order {\n  display: flex;\n  gap: 0.5rem;\n  color: #1f2937;\n}\n\n"
        ".order:hover {\n  background: rgb(0 0 0 / 5%);\n}\n",
    ),
    "scss": (
        "SCSS",
        "main.scss",
        "$gap: 0.5rem;\n\n.order {\n  display: flex;\n  gap: $gap;\n\n  &:hover {\n    opacity: 0.8;\n  }\n}\n",
    ),
    "json": ("JSON", "order.json", '{\n  "id": 1,\n  "total": 9.5,\n  "paid": true,\n  "items": ["pen", "paper"]\n}\n'),
    "yaml": (
        "YAML",
        "order.yaml",
        "# one order\nid: 1\ntotal: 9.5\npaid: true\nitems:\n  - pen\n  - paper\n",
    ),
    "toml": (
        "TOML",
        "order.toml",
        '# one order\n[order]\nid = 1\ntotal = 9.5\npaid = true\nitems = ["pen", "paper"]\n',
    ),
    "xml": ("XML", "order.xml", '<?xml version="1.0"?>\n<order id="1">\n  <total>9.5</total>\n</order>\n'),
    "ini": ("INI", "app.ini", "; settings of the app\n[server]\nhost = localhost\nport = 8080\n"),
    "markdown": (
        "Markdown",
        "README.md",
        "# Orders\n\nSums the **totals** of the orders. See [docs](https://example.com).\n\n- `Order`\n- `total_of`\n",
    ),
    "sql": (
        "SQL",
        "orders.sql",
        "-- the best customers\nSELECT customer_id, SUM(total) AS spent\nFROM orders\nWHERE paid = TRUE\n"
        "GROUP BY customer_id\nORDER BY spent DESC\nLIMIT 10;\n",
    ),
    "shell": (
        "Shell",
        "build.sh",
        '#!/usr/bin/env bash\nset -euo pipefail\n\n# one line for each file\nfor file in "$@"; do\n'
        '  echo "Building ${file}"\ndone\n',
    ),
    "powershell": (
        "PowerShell",
        "build.ps1",
        "# one line for each file\nparam([string[]]$Files)\n\nforeach ($file in $Files) {\n"
        '  Write-Host "Building $file"\n}\n',
    ),
    "dockerfile": (
        "Dockerfile",
        "Dockerfile",
        '# the app\nFROM python:3.14-slim\nWORKDIR /app\nCOPY . .\nRUN pip install .\nCMD ["python", "main.py"]\n',
    ),
    "rust": (
        "Rust",
        "main.rs",
        "struct Order {\n    total: f64,\n}\n\nfn main() {\n    let orders = vec![Order { total: 9.5 }];\n"
        '    let sum: f64 = orders.iter().map(|o| o.total).sum();\n    println!("Total: {sum:.2}");\n}\n',
    ),
    "go": (
        "Go",
        "main.go",
        'package main\n\nimport "fmt"\n\nfunc main() {\n\torders := []float64{9.5, 20}\n\tsum := 0.0\n'
        '\tfor _, total := range orders {\n\t\tsum += total\n\t}\n\tfmt.Printf("Total: %.2f\\n", sum)\n}\n',
    ),
    "cpp": (
        "C and C++",
        "main.cpp",
        "#include <iostream>\n#include <vector>\n\nint main() {\n  std::vector<double> orders{9.5, 20};\n"
        '  double sum = 0;\n  for (double total : orders) sum += total;\n  std::cout << "Total: " << sum;\n}\n',
    ),
    "java": (
        "Java",
        "Main.java",
        "import java.util.List;\n\npublic class Main {\n  public static void main(String[] args) {\n"
        "    double sum = List.of(9.5, 20.0).stream().mapToDouble(d -> d).sum();\n"
        '    System.out.println("Total: " + sum);\n  }\n}\n',
    ),
    "kotlin": (
        "Kotlin",
        "Main.kt",
        "data class Order(val id: Int, val total: Double)\n\nfun main() {\n"
        '    val orders = listOf(Order(1, 9.5))\n    println("Total: ${orders.sumOf { it.total }}")\n}\n',
    ),
    "scala": (
        "Scala",
        "Main.scala",
        "case class Order(id: Int, total: Double)\n\nobject Main extends App {\n"
        '  val orders = List(Order(1, 9.5))\n  println("Total: " + orders.map(_.total).sum)\n}\n',
    ),
    "groovy": (
        "Groovy",
        "build.gradle",
        "plugins {\n    id 'java'\n}\n\ndef orders = [9.5, 20]\nprintln \"Total: ${orders.sum()}\"\n",
    ),
    "csharp": (
        "C#",
        "Program.cs",
        "using System;\nusing System.Linq;\n\nvar orders = new[] { 9.5, 20 };\n// Sum of the totals\n"
        'Console.WriteLine($"Total: {orders.Sum()}");\n',
    ),
    "swift": (
        "Swift",
        "main.swift",
        "struct Order {\n    let total: Double\n}\n\nlet orders = [Order(total: 9.5)]\n"
        'print("Total: \\(orders.map(\\.total).reduce(0, +))")\n',
    ),
    "dart": (
        "Dart",
        "main.dart",
        "void main() {\n  final orders = [9.5, 20.0];\n  final sum = orders.reduce((a, b) => a + b);\n"
        "  print('Total: $sum');\n}\n",
    ),
    "php": (
        "PHP",
        "index.php",
        "<?php\n\n// Sum of the totals\nfunction total_of(array $orders): float\n{\n    return array_sum($orders);\n}\n"
        '\necho "Total: " . total_of([9.5, 20]);\n',
    ),
    "ruby": (
        "Ruby",
        "main.rb",
        "# Sum of the totals\ndef total_of(orders)\n  orders.sum { |order| order[:total] }\nend\n\n"
        'puts "Total: #{total_of([{ total: 9.5 }])}"\n',
    ),
    "lua": (
        "Lua",
        "main.lua",
        "-- Sum of the totals\nlocal function total_of(orders)\n  local sum = 0\n  for _, total in ipairs(orders) do\n"
        '    sum = sum + total\n  end\n  return sum\nend\n\nprint("Total: " .. total_of({ 9.5, 20 }))\n',
    ),
    "perl": (
        "Perl",
        "main.pl",
        'use strict;\nuse warnings;\n\nmy $sum = 0;\n$sum += $_ for (9.5, 20); # the totals\nprint "Total: $sum\\n";\n',
    ),
    "r": ("R", "main.r", '# Sum of the totals\norders <- c(9.5, 20)\ntotal <- sum(orders)\ncat("Total:", total)\n'),
    "julia": (
        "Julia",
        "main.jl",
        '# Sum of the totals\nfunction total_of(orders)\n    return sum(orders)\nend\n\nprintln("Total: ", '
        "total_of([9.5, 20]))\n",
    ),
    "haskell": (
        "Haskell",
        "Main.hs",
        "module Main where\n\n-- Sum of the totals\ntotalOf :: [Double] -> Double\ntotalOf = sum\n\n"
        'main :: IO ()\nmain = putStrLn ("Total: " ++ show (totalOf [9.5, 20]))\n',
    ),
    "clojure": (
        "Clojure",
        "main.clj",
        ';; The totals\n(defn total-of [orders]\n  (reduce + orders))\n\n(println "Total:" (total-of [9.5 20]))\n',
    ),
    "cmake": (
        "CMake",
        "CMakeLists.txt",
        "# the app\ncmake_minimum_required(VERSION 3.28)\nproject(orders)\nadd_executable(orders main.cpp)\n",
    ),
    "protobuf": (
        "Protobuf",
        "order.proto",
        'syntax = "proto3";\n\n// one order\nmessage Order {\n  int32 id = 1;\n  double total = 2;\n}\n',
    ),
    "nginx": (
        "nginx",
        "nginx.conf",
        "# the proxy\nserver {\n  listen 80;\n  location / {\n    proxy_pass http://localhost:8080;\n  }\n}\n",
    ),
    "diff": (
        "Diff",
        "change.diff",
        '--- a/main.py\n+++ b/main.py\n@@ -1,2 +1,2 @@\n-print(total)\n+print(f"Total: {total}")\n done()\n',
    ),
    "": ("Plain text", "notes.txt", "Call the customer about order 2.\nThe paper arrives on Monday.\n"),
}
LANGUAGES = tuple((name, label) for name, (label, _file, _text) in SAMPLES.items())
