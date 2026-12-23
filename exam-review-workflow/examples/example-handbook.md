## 先把最值钱的 20 分钟花掉

这个示例只留**必背卡片**和**易错点**，不写寒暄，不打勾。

### 01 命题与等值

- 「只有 $p$ 才 $q$」：$q\to p$；「除非 $p$ 否则 $q$」：$\neg p\to q$。
- $\neg(p\to q)\Leftrightarrow p\wedge\neg q$，不是 $\neg p\wedge\neg q$。
- 德摩根律：$\neg(p\wedge q)\Leftrightarrow\neg p\vee\neg q$。

> 易错：含自由变元的开语句不是命题；蕴涵前件为假时整个蕴涵为真。

### 02 关系闭包

| 闭包 | 公式 |
|---|---|
| 自反 | $r(R)=R\cup I_A$ |
| 对称 | $s(R)=R\cup R^{-1}$ |
| 传递 | $t(R)=R\cup R^2\cup\cdots\cup R^n\ (n=|A|)$ |

- 复合 $S\circ R$：先 $R$ 后 $S$；$(S\circ R)^{-1}=R^{-1}\circ S^{-1}$。

### 03 树

- 树的五个等价说法：连通且无回路；连通且 $m=n-1$；无回路且 $m=n-1$；任两点恰有一条简单路；删任一边都不连通。
- 满 $m$ 叉树：$n=mi+1$，$l=(m-1)i+1$，$i$ 为分支点数。
- Huffman：每次合并最小两权；$WPL$ 为所有合并权和。
