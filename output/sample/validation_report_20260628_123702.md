# Validation report (20260628_123702)

Image-level comparison points: **341**  
Manual ground-truth column: `manual_ave_stored`  
Gate: MAE (bias-corrected) <= 0.05 mm AND Pearson r >= 0.95

## Best definition: `axis_major_length/mean` -> **PASS**

- Pearson r = 0.9985, Spearman = 0.9950
- Raw MAE = 0.0153 mm, bias = -0.0124 mm
- **MAE after bias correction = 0.0104 mm**
- Mean % error = 0.96%
- auto = 0.996*manual + -0.006

## Diagnosis
- No strong systematic offset or size-dependence after bias correction.

## All definitions

```
                           name   n    bias    mae  pct_err  pearson  spearman  mae_bias_corrected  slope_auto_on_manual  ba_slope  passes_gate
         axis_major_length/mean 341 -0.0124 0.0153   0.9558   0.9985    0.9950              0.0104                0.9962   -0.0023         True
        feret_diameter_max/mean 341  0.0216 0.0219   1.3395   0.9982    0.9954              0.0116                1.0126    0.0143         True
       axis_major_length/median 341 -0.0134 0.0178   1.0968   0.9975    0.9932              0.0135                0.9959   -0.0016         True
      feret_diameter_max/median 341  0.0198 0.0213   1.3045   0.9976    0.9941              0.0136                1.0103    0.0127         True
  equivalent_diameter_area/mean 341 -0.0945 0.0945   5.7810   0.9939    0.9869              0.0235                0.9435   -0.0522         True
equivalent_diameter_area/median 341 -0.0942 0.0942   5.7615   0.9934    0.9865              0.0238                0.9446   -0.0505         True
         axis_minor_length/mean 341 -0.1665 0.1665  10.1795   0.9832    0.9654              0.0382                0.8985   -0.0908         True
       axis_minor_length/median 341 -0.1642 0.1642  10.0419   0.9826    0.9643              0.0389                0.9013   -0.0871         True
```
