mysqldump: [Warning] Using a password on the command line interface can be insecure.
mysqldump: Error: 'Access denied; you need (at least one of) the PROCESS privilege(s) for this operation' when trying to dump tablespaces
-- MySQL dump 10.13  Distrib 8.0.46, for Linux (x86_64)
--
-- Host: localhost    Database: damo
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `orders`
--

DROP TABLE IF EXISTS `orders`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `orders` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_no` varchar(32) NOT NULL,
  `customer_name` varchar(128) NOT NULL,
  `product_desc` text,
  `amount` float DEFAULT '0',
  `delivery_date` datetime DEFAULT NULL,
  `current_node_id` int NOT NULL DEFAULT '1',
  `status` varchar(20) DEFAULT 'pending',
  `version` int DEFAULT '1',
  `created_by` int DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_orders_order_no` (`order_no`),
  KEY `created_by` (`created_by`),
  CONSTRAINT `orders_ibfk_1` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=29 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `orders`
--

LOCK TABLES `orders` WRITE;
/*!40000 ALTER TABLE `orders` DISABLE KEYS */;
INSERT INTO `orders` VALUES (1,'PO-20260724-0001','A公司','工业阀门 x200',156000,'2026-08-15 00:00:00',3,'pending',3,1,'2026-07-24 09:00:00','2026-07-27 05:32:38'),(2,'PO-20260724-0002','B集团','精密齿轮 x500',328000,'2026-08-20 00:00:00',3,'pending',2,1,'2026-07-24 10:30:00','2026-07-27 02:35:09'),(3,'PO-20260725-0001','C工厂','液压缸体 x100',89000,'2026-08-10 00:00:00',3,'pending',1,1,'2026-07-25 08:00:00','2026-07-25 09:30:00'),(4,'PO-20260725-0002','D科技','传感器模组 x1000',445000,'2026-09-01 00:00:00',4,'approved',1,1,'2026-07-25 14:00:00','2026-07-26 10:00:00'),(5,'PO-20260726-0001','E集团','电机总成 x50',720000,'2026-08-25 00:00:00',3,'pending',4,1,'2026-07-26 09:00:00','2026-07-27 07:17:55'),(6,'PO-20260726-0002','A公司','控制面板 x300',210000,'2026-08-18 00:00:00',0,'completed',2,1,'2026-07-26 11:00:00','2026-07-27 02:44:17'),(7,'PO-20260722-0001','F制造','大型轴承 x80',560000,'2026-08-05 00:00:00',0,'completed',3,1,'2026-07-22 08:00:00','2026-07-27 10:00:00'),(8,'PO-20260726-0003','B集团','散热器 x400',135000,'2026-08-22 00:00:00',5,'pending',5,1,'2026-07-26 15:00:00','2026-07-27 07:16:46'),(9,'PO-20260723-0001','C工厂','注塑模具 x20',280000,'2026-08-12 00:00:00',2,'rejected',2,1,'2026-07-23 10:00:00','2026-07-24 14:00:00'),(10,'PO-20260727-0001','D科技','电路板 x5000',95000,'2026-08-30 00:00:00',0,'completed',4,1,'2026-07-27 08:00:00','2026-07-28 00:18:25'),(12,'PO-20260728-134861','TestCustomer',NULL,1000,NULL,2,'pending',2,1,'2026-07-28 03:55:46','2026-07-28 03:57:08'),(13,'PO-20260728-24277','MultiLevelTest',NULL,2000,NULL,5,'pending',5,1,'2026-07-28 03:57:46','2026-07-28 03:58:49'),(14,'PO-20260728-653702','RejectTest',NULL,3000,NULL,2,'pending',2,1,'2026-07-28 03:58:03','2026-07-28 03:58:04'),(15,'PO-20260728-418285','Phase2-P1',NULL,1000,NULL,6,'pending',6,1,'2026-07-28 05:33:04','2026-07-28 05:33:23'),(16,'PO-20260728-276465','Phase2-P2',NULL,2000,NULL,0,'completed',10,1,'2026-07-28 05:35:13','2026-07-28 05:35:23'),(17,'PO-20260728-993623','ParallelTest',NULL,500,NULL,5,'pending',8,1,'2026-07-28 05:35:47','2026-07-28 05:35:52'),(18,'PO-20260728-251906','RejectTest',NULL,100,NULL,2,'pending',3,1,'2026-07-28 05:36:17','2026-07-28 05:36:18'),(19,'PO-20260728-917445','RejectTest',NULL,100,NULL,2,'pending',3,1,'2026-07-28 05:37:24','2026-07-28 05:37:25'),(20,'PO-20260728-154719','RejectTest',NULL,100,NULL,2,'pending',3,1,'2026-07-28 05:37:56','2026-07-28 05:37:57'),(21,'PO-20260728-447341','PrevLevelTest',NULL,200,NULL,2,'pending',3,1,'2026-07-28 05:38:13','2026-07-28 05:38:14'),(22,'PO-20260728-809690','Phase41-Test',NULL,1000,NULL,1,'pending',3,1,'2026-07-28 06:15:40','2026-07-28 06:15:52'),(23,'PO-20260728-567553','Order-A',NULL,100,NULL,1,'pending',1,1,'2026-07-28 06:23:37','2026-07-28 06:23:37'),(24,'PO-20260728-998238','Order-B',NULL,200,NULL,1,'pending',2,1,'2026-07-28 06:24:39','2026-07-28 06:25:01'),(25,'PO-20260728-209138','SkipSoftDeleted',NULL,100,NULL,5,'pending',12,1,'2026-07-28 06:51:02','2026-07-28 06:51:02'),(26,'PO-20260728-410025','v14_test','v14',99,NULL,2,'pending',2,1,'2026-07-28 07:13:59','2026-07-29 01:04:35'),(27,'PO-20260728-988281','v6_test','v6',99,NULL,1,'pending',4,1,'2026-07-28 07:14:50','2026-07-28 07:15:16'),(28,'PO-20260728-289107','v15_test','v15',99,NULL,3,'pending',9,1,'2026-07-28 07:17:38','2026-07-29 01:03:43');
/*!40000 ALTER TABLE `orders` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `order_current_levels`
--

DROP TABLE IF EXISTS `order_current_levels`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `order_current_levels` (
  `order_id` int NOT NULL,
  `node_id` int NOT NULL,
  `current_level_id` int NOT NULL,
  `level_status` varchar(20) NOT NULL DEFAULT 'in_progress',
  `approved_count` int NOT NULL DEFAULT '0',
  `last_action_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `reject_target` varchar(32) DEFAULT NULL,
  `original_level_id` int DEFAULT NULL,
  `original_node_id` int DEFAULT NULL,
  `level_version` int NOT NULL DEFAULT '1',
  PRIMARY KEY (`order_id`),
  KEY `current_level_id` (`current_level_id`),
  KEY `original_level_id` (`original_level_id`),
  CONSTRAINT `order_current_levels_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `order_current_levels_ibfk_2` FOREIGN KEY (`current_level_id`) REFERENCES `node_approval_levels` (`id`),
  CONSTRAINT `order_current_levels_ibfk_3` FOREIGN KEY (`original_level_id`) REFERENCES `node_approval_levels` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `order_current_levels`
--

LOCK TABLES `order_current_levels` WRITE;
/*!40000 ALTER TABLE `order_current_levels` DISABLE KEYS */;
INSERT INTO `order_current_levels` VALUES (12,2,2,'in_progress',0,'2026-07-28 03:57:08',NULL,NULL,NULL,1),(13,5,5,'in_progress',0,'2026-07-28 03:58:49',NULL,NULL,NULL,1),(14,2,2,'in_progress',0,'2026-07-28 03:58:05',NULL,NULL,NULL,1),(17,5,5,'in_progress',0,'2026-07-28 05:35:52',NULL,NULL,NULL,1),(18,2,8,'in_progress',0,'2026-07-28 05:36:19',NULL,NULL,NULL,1),(19,2,8,'in_progress',0,'2026-07-28 05:37:26',NULL,NULL,NULL,1),(20,1,1,'in_progress',0,'2026-07-28 05:37:59',NULL,NULL,NULL,1),(21,2,8,'in_progress',0,'2026-07-28 05:38:15',NULL,NULL,NULL,1),(22,1,15,'in_progress',0,'2026-07-28 06:15:52',NULL,NULL,NULL,1),(23,1,1,'in_progress',0,'2026-07-28 06:23:37',NULL,NULL,NULL,1),(24,1,14,'in_progress',0,'2026-07-28 06:25:01',NULL,NULL,NULL,1),(25,5,22,'in_progress',0,'2026-07-28 06:51:02',NULL,NULL,NULL,4),(27,1,51,'in_progress',1,'2026-07-28 07:15:16',NULL,NULL,NULL,6),(28,3,58,'in_progress',0,'2026-07-29 01:03:43',NULL,NULL,NULL,2);
/*!40000 ALTER TABLE `order_current_levels` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `order_history`
--

DROP TABLE IF EXISTS `order_history`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `order_history` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `from_node` int DEFAULT NULL,
  `to_node` int DEFAULT NULL,
  `action` varchar(20) NOT NULL,
  `operator_id` int DEFAULT NULL,
  `comment` text,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `operator_id` (`operator_id`),
  KEY `ix_order_history_order_id` (`order_id`),
  CONSTRAINT `order_history_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`),
  CONSTRAINT `order_history_ibfk_2` FOREIGN KEY (`operator_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=142 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `order_history`
--

LOCK TABLES `order_history` WRITE;
/*!40000 ALTER TABLE `order_history` DISABLE KEYS */;
INSERT INTO `order_history` VALUES (1,1,0,1,'submit',1,'订单创建','2026-07-24 09:00:00'),(2,2,0,1,'submit',1,'订单创建','2026-07-24 10:30:00'),(3,2,1,2,'approve',2,'技术方案可行，通过','2026-07-24 11:00:00'),(4,3,0,1,'submit',1,'订单创建','2026-07-25 08:00:00'),(5,3,1,2,'approve',2,'','2026-07-25 09:00:00'),(6,3,2,3,'approve',3,'','2026-07-25 09:30:00'),(7,4,0,1,'submit',1,'订单创建','2026-07-25 14:00:00'),(8,4,1,2,'approve',2,'','2026-07-25 16:00:00'),(9,4,2,3,'approve',3,'','2026-07-26 08:00:00'),(10,4,3,4,'approve',3,'进入生产执行','2026-07-26 10:00:00'),(11,5,0,1,'submit',1,'订单创建','2026-07-26 09:00:00'),(12,5,1,2,'approve',2,'','2026-07-26 14:00:00'),(13,5,2,3,'approve',3,'','2026-07-26 16:00:00'),(14,5,3,4,'approve',3,'','2026-07-27 07:00:00'),(15,5,4,5,'approve',4,'进入质检验收','2026-07-27 08:00:00'),(16,6,0,1,'submit',1,'订单创建','2026-07-26 11:00:00'),(17,6,1,2,'approve',2,'','2026-07-26 15:00:00'),(18,6,2,3,'approve',3,'','2026-07-27 07:00:00'),(19,6,3,4,'approve',3,'','2026-07-27 08:00:00'),(20,6,4,5,'approve',4,'','2026-07-27 09:00:00'),(21,7,0,1,'submit',1,'订单创建','2026-07-22 08:00:00'),(22,7,1,2,'approve',2,'','2026-07-22 14:00:00'),(23,7,2,3,'approve',3,'','2026-07-23 09:00:00'),(24,7,3,4,'approve',3,'','2026-07-24 10:00:00'),(25,7,4,5,'approve',4,'','2026-07-25 08:00:00'),(26,7,5,6,'approve',4,'','2026-07-26 09:00:00'),(27,7,6,0,'approve',1,'尾款已结清，订单完成','2026-07-27 10:00:00'),(28,8,0,1,'submit',1,'订单创建','2026-07-26 15:00:00'),(29,9,0,1,'submit',1,'订单创建','2026-07-23 10:00:00'),(30,9,1,2,'approve',2,'技术方案基本可行','2026-07-23 16:00:00'),(31,9,2,2,'reject',3,'工艺设计存在缺陷，驳回修改','2026-07-24 14:00:00'),(32,10,0,1,'submit',1,'订单创建','2026-07-27 08:00:00'),(33,10,1,5,'approve',2,'','2026-07-27 02:21:01'),(34,8,1,2,'approve',2,'','2026-07-27 02:26:49'),(35,8,2,3,'approve',2,'','2026-07-27 02:27:02'),(36,2,2,3,'approve',2,'','2026-07-27 02:35:09'),(37,6,6,NULL,'approve',5,'','2026-07-27 02:44:17'),(38,1,1,2,'approve',2,'','2026-07-27 03:59:30'),(39,1,2,3,'approve',2,'','2026-07-27 05:32:38'),(40,5,5,4,'reject',5,'','2026-07-27 05:33:30'),(41,8,3,4,'approve',3,'','2026-07-27 07:16:22'),(42,8,4,5,'approve',3,'','2026-07-27 07:16:46'),(43,5,4,3,'reject',3,'','2026-07-27 07:17:55'),(44,10,5,6,'approve',4,'','2026-07-28 00:18:12'),(45,10,6,NULL,'approve',4,'','2026-07-28 00:18:25'),(47,12,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 03:55:46'),(49,12,1,2,'approve',1,'test approve','2026-07-28 03:57:08'),(50,13,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 03:57:46'),(51,13,1,2,'approve',1,'节点1 -> 节点2','2026-07-28 03:57:46'),(52,13,2,2,'approve',1,'通过 级别1','2026-07-28 03:57:47'),(53,13,2,3,'approve',1,'node2 L2 ok','2026-07-28 03:57:48'),(54,14,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 03:58:03'),(55,14,1,2,'approve',1,'节点1 -> 节点2','2026-07-28 03:58:04'),(56,14,2,2,'approve',1,'通过 级别1','2026-07-28 03:58:04'),(57,14,2,2,'reject',1,'reject to L1','2026-07-28 03:58:05'),(58,13,3,4,'approve',3,'节点3 -> 节点4','2026-07-28 03:58:48'),(59,13,4,5,'approve',3,'by user2','2026-07-28 03:58:49'),(60,4,4,NULL,'approve',1,NULL,'2026-07-28 05:31:19'),(61,1,3,NULL,'approve',1,'fallback test','2026-07-28 05:31:28'),(62,15,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 05:33:04'),(63,15,1,2,'approve',1,'节点1 -> 节点2','2026-07-28 05:33:04'),(64,15,2,2,'approve',1,'通过 Tech Review','2026-07-28 05:33:05'),(65,15,2,3,'approve',1,'节点2 -> 节点3','2026-07-28 05:33:07'),(66,15,3,3,'approve',1,'通过 级别1','2026-07-28 05:33:08'),(67,15,3,4,'approve',1,'节点3 -> 节点4','2026-07-28 05:33:09'),(68,15,4,4,'approve',1,'通过 级别1','2026-07-28 05:33:10'),(69,15,4,5,'approve',1,'节点4 -> 节点5','2026-07-28 05:33:22'),(70,15,5,6,'approve',1,'节点5 -> 节点6','2026-07-28 05:33:23'),(71,15,6,0,'approve',1,'订单完成','2026-07-28 05:33:24'),(72,15,6,NULL,'approve',1,NULL,'2026-07-28 05:33:25'),(73,15,6,NULL,'approve',1,NULL,'2026-07-28 05:33:26'),(74,16,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 05:35:13'),(75,16,1,2,'approve',1,'节点1 -> 节点2','2026-07-28 05:35:14'),(76,16,2,2,'approve',1,'通过 Tech Review','2026-07-28 05:35:15'),(77,16,2,3,'approve',1,'节点2 -> 节点3','2026-07-28 05:35:16'),(78,16,3,3,'approve',1,'通过 级别1','2026-07-28 05:35:17'),(79,16,3,4,'approve',1,'节点3 -> 节点4','2026-07-28 05:35:18'),(80,16,4,4,'approve',1,'通过 级别1','2026-07-28 05:35:19'),(81,16,4,5,'approve',1,'节点4 -> 节点5','2026-07-28 05:35:21'),(82,16,5,6,'approve',1,'节点5 -> 节点6','2026-07-28 05:35:22'),(83,16,6,0,'approve',1,'订单完成','2026-07-28 05:35:23'),(84,17,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 05:35:47'),(85,17,1,2,'approve',1,'节点1 -> 节点2','2026-07-28 05:35:48'),(86,17,2,2,'approve',1,'通过 Tech Review','2026-07-28 05:35:48'),(87,17,2,3,'approve',1,'节点2 -> 节点3','2026-07-28 05:35:49'),(88,17,3,3,'approve',1,'通过 级别1','2026-07-28 05:35:49'),(89,17,3,4,'approve',1,'节点3 -> 节点4','2026-07-28 05:35:49'),(90,17,4,4,'approve',1,'通过 级别1','2026-07-28 05:35:50'),(91,17,4,5,'approve',3,'2nd','2026-07-28 05:35:52'),(92,18,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 05:36:17'),(93,18,1,2,'approve',1,'节点1 -> 节点2','2026-07-28 05:36:17'),(94,18,2,2,'approve',1,'通过 Tech Review','2026-07-28 05:36:18'),(95,18,2,2,'reject',1,'reject','2026-07-28 05:36:19'),(96,19,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 05:37:24'),(97,19,1,2,'approve',1,'节点1 -> 节点2','2026-07-28 05:37:25'),(98,19,2,2,'approve',1,'通过 Tech Review','2026-07-28 05:37:25'),(99,19,2,2,'reject',1,'reject','2026-07-28 05:37:26'),(100,20,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 05:37:56'),(101,20,1,2,'approve',1,'节点1 -> 节点2','2026-07-28 05:37:56'),(102,20,2,2,'approve',1,'通过 Tech Review','2026-07-28 05:37:57'),(103,20,2,2,'reject',1,'reject','2026-07-28 05:37:58'),(104,20,2,1,'reject',1,'驳回至 prev_node','2026-07-28 05:37:59'),(105,21,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 05:38:13'),(106,21,1,2,'approve',1,'节点1 -> 节点2','2026-07-28 05:38:13'),(107,21,2,2,'approve',1,'通过 Tech Review','2026-07-28 05:38:14'),(108,21,2,2,'reject',1,'驳回至 prev_level','2026-07-28 05:38:15'),(109,22,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 06:15:40'),(110,22,1,1,'approve',1,'通过 级别1','2026-07-28 06:15:41'),(111,22,1,1,'approve',1,'通过 222','2026-07-28 06:15:52'),(112,23,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 06:23:37'),(113,24,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 06:24:40'),(114,24,1,1,'approve',1,'通过 级别1','2026-07-28 06:25:01'),(115,25,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 06:51:02'),(116,25,1,1,'approve',1,'通过 级别1','2026-07-28 06:51:02'),(117,25,1,1,'approve',1,'通过 222','2026-07-28 06:51:02'),(118,25,1,2,'approve',1,'节点1 -> 节点2','2026-07-28 06:51:02'),(119,25,2,2,'approve',1,'通过 Tech Review','2026-07-28 06:51:02'),(120,25,2,2,'approve',1,'通过 级别2','2026-07-28 06:51:02'),(121,25,2,2,'approve',1,'通过 1','2026-07-28 06:51:02'),(122,25,2,3,'approve',1,'节点2 -> 节点3','2026-07-28 06:51:02'),(123,25,3,3,'approve',1,'通过 级别1','2026-07-28 06:51:02'),(124,25,3,4,'approve',1,'节点3 -> 节点4','2026-07-28 06:51:02'),(125,25,4,4,'approve',1,'通过 级别1','2026-07-28 06:51:02'),(126,25,4,5,'approve',1,'节点4 -> 节点5','2026-07-28 06:51:02'),(127,26,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 07:13:59'),(128,27,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 07:14:50'),(129,27,1,1,'approve',1,'通过 L1','2026-07-28 07:15:16'),(130,27,1,1,'approve',1,'通过 L2','2026-07-28 07:15:16'),(131,27,1,1,'approve',1,'通过 boss','2026-07-28 07:15:16'),(132,28,0,1,'submit',1,'璁㈠崟鍒涘缓','2026-07-28 07:17:38'),(133,28,1,1,'approve',1,'通过 L1','2026-07-28 07:17:41'),(134,28,1,1,'approve',1,'通过 L2','2026-07-28 07:17:41'),(135,28,1,1,'approve',1,'通过 boss','2026-07-28 07:17:41'),(136,28,1,2,'approve',1,'节点1 -> 节点2','2026-07-28 07:17:51'),(137,28,2,2,'approve',1,'通过 Tech Review','2026-07-28 07:17:51'),(138,28,2,2,'approve',1,'通过 级别2','2026-07-28 07:17:51'),(139,28,2,2,'approve',1,'通过 1','2026-07-29 00:31:55'),(140,28,2,3,'approve',2,'节点2 -> 节点3','2026-07-29 01:03:43'),(141,26,1,2,'approve',2,'节点1 -> 节点2','2026-07-29 01:04:35');
/*!40000 ALTER TABLE `order_history` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `level_approval_records`
--

DROP TABLE IF EXISTS `level_approval_records`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `level_approval_records` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `level_id` int NOT NULL,
  `user_id` int NOT NULL,
  `action` varchar(20) NOT NULL,
  `comment` text,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `user_id` (`user_id`),
  KEY `ix_level_approval_records_created_at` (`created_at`),
  KEY `ix_level_approval_records_level_id` (`level_id`),
  KEY `ix_level_approval_records_order_id` (`order_id`),
  CONSTRAINT `level_approval_records_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `level_approval_records_ibfk_2` FOREIGN KEY (`level_id`) REFERENCES `node_approval_levels` (`id`),
  CONSTRAINT `level_approval_records_ibfk_3` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=84 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `level_approval_records`
--

LOCK TABLES `level_approval_records` WRITE;
/*!40000 ALTER TABLE `level_approval_records` DISABLE KEYS */;
INSERT INTO `level_approval_records` VALUES (2,12,1,1,'approve','test approve','2026-07-28 03:57:08'),(3,13,1,1,'approve',NULL,'2026-07-28 03:57:46'),(4,13,2,1,'approve','node2 L1 ok','2026-07-28 03:57:47'),(5,13,8,1,'approve','node2 L2 ok','2026-07-28 03:57:48'),(6,14,1,1,'approve',NULL,'2026-07-28 03:58:04'),(7,14,2,1,'approve',NULL,'2026-07-28 03:58:04'),(8,14,8,1,'reject','reject to L1','2026-07-28 03:58:05'),(9,13,3,3,'approve',NULL,'2026-07-28 03:58:48'),(10,13,4,3,'approve','by user2','2026-07-28 03:58:49'),(11,15,1,1,'approve',NULL,'2026-07-28 05:33:04'),(12,15,8,1,'approve',NULL,'2026-07-28 05:33:05'),(13,15,2,1,'approve',NULL,'2026-07-28 05:33:07'),(14,15,3,1,'approve',NULL,'2026-07-28 05:33:08'),(15,15,9,1,'approve',NULL,'2026-07-28 05:33:09'),(16,15,4,1,'approve',NULL,'2026-07-28 05:33:10'),(17,15,10,1,'approve',NULL,'2026-07-28 05:33:21'),(18,15,10,1,'approve',NULL,'2026-07-28 05:33:22'),(19,15,5,1,'approve',NULL,'2026-07-28 05:33:23'),(20,15,6,1,'approve',NULL,'2026-07-28 05:33:24'),(21,16,1,1,'approve',NULL,'2026-07-28 05:35:14'),(22,16,8,1,'approve',NULL,'2026-07-28 05:35:15'),(23,16,2,1,'approve',NULL,'2026-07-28 05:35:16'),(24,16,3,1,'approve',NULL,'2026-07-28 05:35:17'),(25,16,9,1,'approve',NULL,'2026-07-28 05:35:18'),(26,16,4,1,'approve',NULL,'2026-07-28 05:35:19'),(27,16,10,1,'approve',NULL,'2026-07-28 05:35:20'),(28,16,10,1,'approve',NULL,'2026-07-28 05:35:21'),(29,16,5,1,'approve',NULL,'2026-07-28 05:35:22'),(30,16,6,1,'approve',NULL,'2026-07-28 05:35:23'),(31,17,1,1,'approve',NULL,'2026-07-28 05:35:48'),(32,17,8,1,'approve',NULL,'2026-07-28 05:35:48'),(33,17,2,1,'approve',NULL,'2026-07-28 05:35:49'),(34,17,3,1,'approve',NULL,'2026-07-28 05:35:49'),(35,17,9,1,'approve',NULL,'2026-07-28 05:35:49'),(36,17,4,1,'approve',NULL,'2026-07-28 05:35:50'),(37,17,10,1,'approve','1st','2026-07-28 05:35:51'),(38,17,10,3,'approve','2nd','2026-07-28 05:35:52'),(39,18,1,1,'approve',NULL,'2026-07-28 05:36:17'),(40,18,8,1,'approve',NULL,'2026-07-28 05:36:18'),(41,18,2,1,'reject','reject','2026-07-28 05:36:19'),(43,19,1,1,'approve',NULL,'2026-07-28 05:37:25'),(44,19,8,1,'approve',NULL,'2026-07-28 05:37:25'),(45,19,2,1,'reject','reject','2026-07-28 05:37:26'),(47,20,1,1,'approve',NULL,'2026-07-28 05:37:56'),(48,20,8,1,'approve',NULL,'2026-07-28 05:37:57'),(49,20,2,1,'reject','reject','2026-07-28 05:37:58'),(50,20,8,1,'reject',NULL,'2026-07-28 05:37:59'),(51,21,1,1,'approve',NULL,'2026-07-28 05:38:13'),(52,21,8,1,'approve',NULL,'2026-07-28 05:38:14'),(53,21,2,1,'reject',NULL,'2026-07-28 05:38:15'),(54,22,1,1,'approve',NULL,'2026-07-28 06:15:41'),(55,22,14,1,'approve',NULL,'2026-07-28 06:15:52'),(56,24,17,1,'approve','1st','2026-07-28 06:24:41'),(57,24,17,1,'approve','2nd by admin','2026-07-28 06:25:01'),(58,25,18,1,'approve',NULL,'2026-07-28 06:51:02'),(59,25,14,1,'approve',NULL,'2026-07-28 06:51:02'),(60,25,15,1,'approve',NULL,'2026-07-28 06:51:02'),(61,25,8,1,'approve',NULL,'2026-07-28 06:51:02'),(62,25,2,1,'approve',NULL,'2026-07-28 06:51:02'),(63,25,12,1,'approve',NULL,'2026-07-28 06:51:02'),(64,25,16,1,'approve',NULL,'2026-07-28 06:51:02'),(65,25,3,1,'approve',NULL,'2026-07-28 06:51:02'),(66,25,9,1,'approve',NULL,'2026-07-28 06:51:02'),(67,25,4,1,'approve',NULL,'2026-07-28 06:51:02'),(68,25,10,1,'approve',NULL,'2026-07-28 06:51:02'),(69,25,10,1,'approve',NULL,'2026-07-28 06:51:02'),(70,27,48,1,'approve',NULL,'2026-07-28 07:15:16'),(71,27,49,1,'approve',NULL,'2026-07-28 07:15:16'),(72,27,50,1,'approve',NULL,'2026-07-28 07:15:16'),(73,27,51,1,'approve',NULL,'2026-07-28 07:15:16'),(74,28,48,1,'approve',NULL,'2026-07-28 07:17:41'),(75,28,49,1,'approve',NULL,'2026-07-28 07:17:41'),(76,28,50,1,'approve',NULL,'2026-07-28 07:17:41'),(77,28,51,1,'approve',NULL,'2026-07-28 07:17:41'),(78,28,51,1,'approve',NULL,'2026-07-28 07:17:51'),(79,28,8,1,'approve',NULL,'2026-07-28 07:17:51'),(80,28,2,1,'approve',NULL,'2026-07-28 07:17:51'),(81,28,12,1,'approve','','2026-07-29 00:31:55'),(82,28,16,2,'approve','','2026-07-29 01:03:43'),(83,26,25,2,'approve','','2026-07-29 01:04:35');
/*!40000 ALTER TABLE `level_approval_records` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-07-29  1:25:40
