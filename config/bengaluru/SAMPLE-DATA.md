# Sample Bengaluru seed (paste into CSV files when scaffolding)

Plan mode cannot create `.csv` files; copy these into `config/bengaluru/` in Agent mode or manually.

## stops.csv

```csv
stop_code,name,lat,lng
MAJESTIC,Kempegowda Bus Station,12.9767,77.5713
SILK,Silk Board,12.9177,77.6238
ECITY,Electronic City,12.8452,77.6600
```

## routes.csv

```csv
route_code,name
335E,Majestic - Electronic City
```

## route_stops.csv

```csv
route_code,stop_code,sequence
335E,MAJESTIC,1
335E,SILK,2
335E,ECITY,3
```

## buses.csv

```csv
bus_code,route_code,active
DEMO001,335E,true
```

## fares.csv

```csv
route_code,from_stop_code,to_stop_code,amount_rupees
335E,MAJESTIC,SILK,15
335E,MAJESTIC,ECITY,25
335E,SILK,ECITY,20
```
