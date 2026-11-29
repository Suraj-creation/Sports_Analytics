<p align="center">
  <img src="docs/readme/project-art.webp" alt="Review lamp locating a shuttle impact and opening its replay frames" width="220">
</p>

<h1 align="center">Badminton AI</h1>

<p align="center"><strong>Turn match footage into rally-by-rally evidence a player can review.</strong></p>

A sports analytics platform with badminton as its first domain. The code and product plan separate reusable processing and review infrastructure from badminton-specific court geometry, scoring, shot semantics, and metrics. Performance and coverage depend on camera placement and the available analysis pipeline.

## Product workflow

The [product brief](PRODUCT.md) describes the footage-to-review workflow. The [badminton design spec](Design/Badminton_Analytics_Complete_Product_Design_Spec_v1.md) documents what players should see and what the current prototype needs to validate.

## Implementation

The [analytics API code](apps/api/src/bai_api/product_analytics.py) projects processing results into product-level analytics. The [web app](apps/web) and [API](apps/api) live in the same repository as the domain pipeline.

## Author

Project development by [Suraj Kumar](https://github.com/Suraj-creation). The repository documents the origin and evaluation limits of integrated research components.

## License

See the [repository license](LICENSE.txt).

[Previous README at this revision](https://github.com/Suraj-creation/Sports_Analytics/blob/b43e06a06e722a4b4b2b24225d159f07c4caaf15/README.md).
